// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cerrno>
#include <cstdio>
#include <fcntl.h>
#include <mutex>
#include <string>
#include <unistd.h>
#include <nlohmann/json.hpp>

namespace save244 {
// The last published document is never opened for writing, even if a
// filesystem cannot rename over an existing file.
inline bool publish(const std::string &path, const nlohmann::json &value, int indent) {
    static std::mutex writes;
    std::lock_guard<std::mutex> guard(writes);
    const auto body = value.dump(indent, ' ', false, nlohmann::json::error_handler_t::replace) + "\n";
    const auto tmp = path + ".tmp";
    if (::unlink(tmp.c_str()) && errno != ENOENT) return false;
    const int fd = ::open(tmp.c_str(), O_WRONLY|O_CREAT|O_EXCL, 0600);
    if (fd < 0) return false;
    size_t off = 0;
    while (off < body.size()) {
        const auto n = ::write(fd, body.data()+off, body.size()-off);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        off += size_t(n);
    }
    const bool complete = off == body.size() && ::fsync(fd) == 0;
    if (::close(fd)==0 && complete && std::rename(tmp.c_str(), path.c_str())==0) return true;
    ::unlink(tmp.c_str());
    return false;
}
}
