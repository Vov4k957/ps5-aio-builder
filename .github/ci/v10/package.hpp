#pragma once
#include "model_plan.hpp"
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <dirent.h>
#include <string>
#include <sys/stat.h>
#include <vector>

namespace package10 {
using ps5lm::ModelInfo;
using Args = std::vector<std::string>;


struct Package {
    ModelInfo model;
    Args parts;
    std::string error;
};

// Use GGUF metadata for the roles and split order. The package is immutable,
// so scan it once before boot and reuse the result when settings change.
inline Package discover(const std::string & dir) {
    Package pkg;
    DIR * d = opendir(dir.c_str());
    if (!d) { pkg.error = "Missing models folder in PKG"; return pkg; }
    Args names;
    while (dirent * e = readdir(d)) {
        const std::string name = e->d_name;
        if (name.empty() || name.front() == '.' || name.size() <= 5) continue;
        auto ext = name.substr(name.size()-5);
        for (auto & c : ext) c = (char)std::tolower((unsigned char)c);
        if (ext != ".gguf") continue;
        const auto path = dir + "/" + name;
        struct stat st{};
        if (stat(path.c_str(), &st) == 0 && S_ISREG(st.st_mode) && st.st_size >= 24) names.push_back(path);
    }
    closedir(d);
    std::sort(names.begin(), names.end());
    std::vector<ModelInfo> more, projectors;
    for (const auto & path : names) {
        auto m = ps5lm::read_package_header(path);
        if (m.pkg_kind == "adapter" || m.pkg_kind == "lora") continue;
        if (m.pkg_kind == "mmproj" || m.arch == "clip" || !m.projector_type.empty()) {
            projectors.push_back(m);
            continue;
        }
        if (m.pkg_index > 0) { more.push_back(m); continue; }
        if (!m.ok || m.arch.empty() || (!m.pkg_kind.empty() && m.pkg_kind != "model")) continue;
        if (!pkg.model.path.empty()) {
            pkg.error = "Multiple language models in PKG. Keep one model and its parts.";
            return pkg;
        }
        pkg.model = m;
    }
    auto & main = pkg.model;
    if (main.path.empty()) { pkg.error = "No valid main GGUF in /app0/models"; return pkg; }
    if (main.pkg_count > names.size() || main.pkg_count > 65535) {
        pkg.error = "Missing GGUF parts in PKG"; return pkg;
    }
    pkg.parts.resize(std::max<size_t>(1, main.pkg_count));
    pkg.parts[0] = main.path;
    for (const auto & p : more) {
        if (p.pkg_count != pkg.parts.size() || p.pkg_index >= pkg.parts.size() ||
            (main.pkg_tensors && p.pkg_tensors && main.pkg_tensors != p.pkg_tensors) ||
            (!p.arch.empty() && p.arch != main.arch) || !pkg.parts[p.pkg_index].empty()) {
            pkg.error = "Inconsistent or duplicate GGUF parts in PKG"; return pkg;
        }
        pkg.parts[p.pkg_index] = p.path;
        main.file_bytes += p.file_bytes;
    }
    for (const auto & path : pkg.parts) {
        if (path.empty()) { pkg.error = "Incomplete GGUF in PKG"; return pkg; }
    }
    for (const auto & p : projectors) {
        if (p.projection_dim && main.n_embd && p.projection_dim != main.n_embd) continue;
        if (!main.mmproj.empty()) {
            // An ambiguous vision module must not prevent text-only startup.
            main.mmproj.clear(); main.mmproj_bytes = 0; main.projector_type.clear();
            break;
        }
        main.mmproj = p.path;
        main.mmproj_bytes = p.file_bytes;
        main.projector_type = p.projector_type;
    }
    return pkg;
}

// Parse the app's one-argument-per-line format. Never open a previous
// model path, and never write the resolved package name to app-args.txt.
inline Args resolve(const Args & input, const ModelInfo & model) {
    Args out{"-m", model.path};
    bool vision = false, disabled = false;
    for (size_t i = 0; i < input.size(); ++i) {
        const auto & arg = input[i];
        const size_t eq = arg.find('=');
        const auto key = arg.substr(0, eq);
        const bool projector = key == "--mmproj" || key == "-mm" || key == "--mmproj-url";
        if (key == "-m" || key == "--model" || key == "--model-url" || key == "-mu" ||
            key == "-hf" || key == "--hf-repo" || key == "--hf-file" || key == "-hff" ||
            key == "--models-dir" || key == "--models-preset" || projector) {
            if (eq == std::string::npos && i + 1 < input.size() && input[i+1].rfind("-", 0) != 0) ++i;
            vision |= projector;
            continue;
        }
        if (key == "--no-mmproj") disabled = true;
        out.push_back(arg);
    }
    if (vision && !disabled && !model.mmproj.empty()) out.insert(out.end(), {"--mmproj", model.mmproj});
    return out;
}

inline bool publish_parts(const Package & pkg) {
    for (size_t i = 0; i < pkg.parts.size(); ++i) {
        const auto key = "PS5LM_PKG_PART_" + std::to_string(i);
        if (::setenv(key.c_str(), pkg.parts[i].c_str(), 1) != 0) return false;
    }
    return true;
}
} // namespace package10
