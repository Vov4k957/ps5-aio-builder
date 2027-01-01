// SPDX-License-Identifier: GPL-3.0-or-later
// Included once, after the pinned public-domain vendor SHA in main.cpp.
// Keep its transform, constants, byte counter, padding and finalization.
#undef a
#undef b
#undef c
#undef d
#undef e
#undef f
#undef g
#undef h
#undef R
#undef RX_8
#undef Ch
#undef Maj
#undef blk0
#undef blk2
#include <cstddef>
#include <cstring>
#include <type_traits>
#if defined(__x86_64__) && (defined(__GNUC__) || defined(__clang__)) && \
    __has_include(<cpuid.h>) && __has_include(<immintrin.h>) && __has_include(<shaintrin.h>)
#include <cpuid.h>
#include <immintrin.h>
#define PS5LM_SHA244 __attribute__((target("sha,ssse3,sse4.1")))
#endif

namespace startup244 {
using Blocks = void (*)(uint32_t *, const unsigned char *, size_t);
constexpr bool block_abi = std::is_standard_layout<sha256_t>::value &&
    sizeof(sha256_t)==104 && offsetof(sha256_t,state)==0 && sizeof(sha256_t::state)==32 &&
    offsetof(sha256_t,count)==32 && sizeof(sha256_t::count)==8 &&
    offsetof(sha256_t,buffer)==40 && sizeof(sha256_t::buffer)==64 && SHA256_DIGEST_SIZE==32;

static void scalar(uint32_t *state, const unsigned char *p, size_t count) {
    for (; count; --count,p+=64) {
        uint32_t words[16];
        for (unsigned i=0; i<16; ++i) {
            const auto *q=p+i*4;
            words[i]=(uint32_t(q[0])<<24)|(uint32_t(q[1])<<16)|(uint32_t(q[2])<<8)|q[3];
        }
        sha256_transform(state,words);
    }
}

#ifdef PS5LM_SHA244
static bool cpu_sha() {
    unsigned eax,ebx,ecx,edx;
    if (sizeof(void*)!=8 || __get_cpuid_max(0,nullptr)<7) return false;
    __cpuid(1,eax,ebx,ecx,edx);
    constexpr unsigned xmm=(1u<<24)|(1u<<25)|(1u<<26), extra=(1u<<9)|(1u<<19);
    if ((edx&xmm)!=xmm || (ecx&extra)!=extra) return false;
    __cpuid_count(7,0,eax,ebx,ecx,edx);
    return (ebx&(1u<<29))!=0;
}

// Only this code uses the SHA extensions. No change to the TU's target.
// Intrinsics use low-to-high lanes FEBA / HGDC, and four message words.
PS5LM_SHA244 static inline void four(__m128i &abef, __m128i &cdgh, __m128i w, unsigned i) {
    auto x=_mm_add_epi32(w,_mm_loadu_si128(reinterpret_cast<const __m128i*>(K+i)));
    cdgh=_mm_sha256rnds2_epu32(cdgh,abef,x);
    abef=_mm_sha256rnds2_epu32(abef,cdgh,_mm_shuffle_epi32(x,0x0e));
}
PS5LM_SHA244 static inline __m128i next(__m128i w0,__m128i w1,__m128i w2,__m128i w3) {
    const auto sum=_mm_add_epi32(_mm_sha256msg1_epu32(w0,w1),_mm_alignr_epi8(w3,w2,4));
    return _mm_sha256msg2_epu32(sum,w3);
}
PS5LM_SHA244 __attribute__((noinline))
static void extensions(uint32_t *state, const unsigned char *p, size_t count) {
    const auto swap=_mm_setr_epi8(3,2,1,0,7,6,5,4,11,10,9,8,15,14,13,12);
    const auto first=_mm_shuffle_epi32(_mm_loadu_si128(reinterpret_cast<const __m128i*>(state)),0xb1);
    const auto last=_mm_shuffle_epi32(_mm_loadu_si128(reinterpret_cast<const __m128i*>(state+4)),0x1b);
    auto abef=_mm_alignr_epi8(first,last,8);
    auto cdgh=_mm_blend_epi16(last,first,0xf0);
    for (; count; --count,p+=64) {
        const auto a0=abef,c0=cdgh;
        auto w0=_mm_shuffle_epi8(_mm_loadu_si128(reinterpret_cast<const __m128i*>(p)),swap);
        auto w1=_mm_shuffle_epi8(_mm_loadu_si128(reinterpret_cast<const __m128i*>(p+16)),swap);
        auto w2=_mm_shuffle_epi8(_mm_loadu_si128(reinterpret_cast<const __m128i*>(p+32)),swap);
        auto w3=_mm_shuffle_epi8(_mm_loadu_si128(reinterpret_cast<const __m128i*>(p+48)),swap);
        for (unsigned i=0; i<48; i+=16) {
            four(abef,cdgh,w0,i);    w0=next(w0,w1,w2,w3);
            four(abef,cdgh,w1,i+4);  w1=next(w1,w2,w3,w0);
            four(abef,cdgh,w2,i+8);  w2=next(w2,w3,w0,w1);
            four(abef,cdgh,w3,i+12); w3=next(w3,w0,w1,w2);
        }
        four(abef,cdgh,w0,48); four(abef,cdgh,w1,52);
        four(abef,cdgh,w2,56); four(abef,cdgh,w3,60);
        abef=_mm_add_epi32(abef,a0);
        cdgh=_mm_add_epi32(cdgh,c0);
    }
    const auto t=_mm_shuffle_epi32(abef,0x1b);
    cdgh=_mm_shuffle_epi32(cdgh,0xb1);
    _mm_storeu_si128(reinterpret_cast<__m128i*>(state),_mm_blend_epi16(t,cdgh,0xf0));
    _mm_storeu_si128(reinterpret_cast<__m128i*>(state+4),_mm_alignr_epi8(cdgh,t,8));
}
#undef PS5LM_SHA244
#define PS5LM_HAS_BLOCKS244 1
#endif

static void feed(Blocks blocks,sha256_t *ctx,const unsigned char *p,size_t n) {
    if (!blocks || n<64) return sha256_update(ctx,p,n);
    const size_t partial=ctx->count&63;
    if (partial) {
        const auto fill=64-partial;
        sha256_update(ctx,p,fill);
        p+=fill;
        n-=fill;
    }
    if (n>=64) {
        blocks(ctx->state,p,n/64);
        const size_t used=n&~size_t(63);
        p+=used;
        ctx->count+=used;
        n-=used;
    }
    if (n) sha256_update(ctx,p,n);
}

static bool checked(Blocks blocks) {
    // SHA-256 of bytes 0..255 repeated four times, then 0..55.
    constexpr unsigned char expected[32]={
        0x6c,0x6a,0x0f,0x71,0x89,0xcd,0x3d,0x77,0x70,0x79,0x68,0x2d,0x77,0x77,0x0d,0x3b,
        0x13,0xbc,0x0c,0x94,0x2c,0xb2,0xa4,0x64,0xb3,0xeb,0x8e,0x16,0x2c,0x6c,0x32,0x74};
    unsigned char input[1081],result[32];
    for (size_t i=0;i<1080;++i) input[i+1]=static_cast<unsigned char>(i);
    sha256_t ctx;
    sha256_init(&ctx);
    feed(blocks,&ctx,input+1,19);
    feed(blocks,&ctx,input+20,1061);
    sha256_final(&ctx,result);
    return !std::memcmp(result,expected,sizeof(result));
}
struct Backend { Blocks blocks; const char *name; };
static Backend select_backend() {
    if (block_abi) {
#ifdef PS5LM_HAS_BLOCKS244
        if (cpu_sha() && checked(extensions)) return {extensions,"sha-ni"};
#undef PS5LM_HAS_BLOCKS244
#endif
        if (checked(scalar)) return {scalar,"scalar-block"};
    }
    return {nullptr,"vendor"};
}
static const Backend &current() {
    static const Backend backend=select_backend();
    return backend;
}
const char *backend() { return current().name; }
void update(sha256_t *ctx,const unsigned char *p,size_t n) {
    feed(current().blocks,ctx,p,n);
}
}
