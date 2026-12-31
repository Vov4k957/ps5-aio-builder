// Within ltrial. IQ4_XS was published as one GGUF. Authenticate the reconstructed
// original against the pinned upstream hash as well as checking the embedded
// first-shard digest. Nothing is written and no second copy of PLE is needed.
struct IQ4Original {
    static constexpr uint64_t header_bytes=@HEAD_SIZE@ULL,ple_bytes=@PLE_BYTES@ULL;
    static constexpr uint64_t offset=@PLE_OFFSET@ULL-header_bytes;
    static constexpr size_t table_header=192;
    static constexpr uint64_t first_header=@FIRST_SIZE@ULL+header_bytes+ple_bytes-@WHOLE_SIZE@ULL;
    static constexpr uint64_t packed_size=@PACKED_SIZE@ULL;
    std::string table;
    sha256_t digest{};
    bool inserted=false;

    bool table_header_ok(const std::string &path){
        std::unique_ptr<std::FILE,decltype(&std::fclose)> f(std::fopen(path.c_str(),"rb"),std::fclose);
        table.resize(table_header);
        return f && std::fread(table.data(),1,table.size(),f.get())==table.size() &&
            hash(table)=="@PLE_HEAD_SHA@";
    }

    bool headers(const std::string &first,const std::string &path){
        return first.size()==first_header && hash(first)=="@FIRST_HEADER_SHA@" && table_header_ok(path);
    }

    bool begin(const std::string &first,size_t directory_bytes){
        // Reverse packed_iq4.split_headers only on the two pinned headers.
        // GGUF v3 has 24 fixed bytes. The three split fields occupy 82 bytes.
        constexpr size_t split=82,prefix=24+split;
        if(directory_bytes>first.size() || first.size()-directory_bytes<prefix)return false;
        size_t pos=first.size()-directory_bytes;
        // Share the original tokenizer bytes. Only the small tensor directory
        // needs to be rewritten, not another 11 MB copy of the metadata.
        const size_t metadata=pos-split;
        if(metadata>=header_bytes)return false;
        std::string header=first.substr(0,24);
        const uint64_t nt=912,nk=63;
        std::memcpy(header.data()+8,&nt,8);
        std::memcpy(header.data()+16,&nk,8);
        sha256_init(&digest);
        sha256_update(&digest,reinterpret_cast<const unsigned char*>(header.data()),header.size());
        sha256_update(&digest,reinterpret_cast<const unsigned char*>(first.data()+24),metadata-24);
        std::string directory;
        directory.reserve(header_bytes-metadata);
        bool restored=false;
        for(unsigned i=0;i<911;++i){
            // u64 name length, name, u32 rank, dimensions, type, data offset.
            if(first.size()-pos<12)return false;
            uint64_t len,off;
            uint32_t rank;
            std::memcpy(&len,first.data()+pos,8);
            if(len>first.size()-pos-12)return false;
            std::memcpy(&rank,first.data()+pos+8+len,4);
            const size_t entry=24+len+8ULL*rank;
            if(rank<1||rank>4||entry>first.size()-pos)return false;
            std::memcpy(&off,first.data()+pos+entry-8,8);
            if(off==offset){
                // The canonical PLE entry is 67 bytes including its old offset.
                directory.append(table,prefix,67-8);
                directory.append(reinterpret_cast<const char*>(&offset),8);
                restored=true;
            }
            if(off>=offset)off+=ple_bytes;
            directory.append(first,pos,entry-8);
            directory.append(reinterpret_cast<const char*>(&off),8);
            pos+=entry;
        }
        const auto size=header_bytes-metadata;
        if(!restored || directory.size()>size || size-directory.size()>=32)return false;
        directory.resize(size,'\0');
        sha256_update(&digest,reinterpret_cast<const unsigned char*>(directory.data()),directory.size());
        auto head=digest;
        return finish(head)=="@HEAD_SHA@";
    }

    bool insert(const std::string &path,std::vector<unsigned char> &buf){
        std::unique_ptr<std::FILE,decltype(&std::fclose)> f(std::fopen(path.c_str(),"rb"),std::fclose);
        if(inserted || !f || std::fread(buf.data(),1,table_header,f.get())!=table_header ||
           std::memcmp(buf.data(),table.data(),table_header))return false;
        // The pinned whole-file digest already authenticates every PLE byte.
        // Its split header was verified above and is not part of the original.
        for(uint64_t left=ple_bytes;left;){
            const auto part=std::min<uint64_t>(left,buf.size());
            if(std::fread(buf.data(),1,part,f.get())!=part)return false;
            sha256_update(&digest,buf.data(),part);
            left-=part;
        }
        inserted=true;
        return true;
    }
    bool verified(){return inserted && finish(digest)=="@WHOLE_SHA@";}
};
