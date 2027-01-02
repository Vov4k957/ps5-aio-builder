struct IQ4Original {
    static constexpr uint64_t header_bytes=@HEAD_SIZE@ULL,ple_bytes=@PLE_BYTES@ULL;
    static constexpr uint64_t offset=@PLE_OFFSET@ULL-header_bytes;
    static constexpr size_t table_header=192;
    static constexpr uint64_t first_header=@FIRST_SIZE@ULL+header_bytes+ple_bytes-@WHOLE_SIZE@ULL;
    static constexpr uint64_t packed_size=@PACKED_SIZE@ULL;
    bool headers(const std::string &first)const{
        return first.size()==first_header && hash(first)=="@FIRST_HEADER_SHA@";
    }
};
