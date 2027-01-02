// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <string>
#include <sys/stat.h>
namespace weights244 {
// Metadata only. The identity of the installation is mixed in independently.
// Never use a stat token as a SHA pin or as proof of the file's contents.
inline std::string stamp(const std::string& path,const struct stat& s){
    return std::to_string(path.size())+":"+path+":"+std::to_string(uint64_t(s.st_size))+":"+
        std::to_string(uint64_t(s.st_ino))+":"+std::to_string(uint64_t(s.st_mtime))+":"+
        std::to_string(uint64_t(s.st_ctime));
}
}
