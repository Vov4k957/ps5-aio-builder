"""PS5LM 0.13.0 fixes on top of the package menu and 0140 cache guards."""
from edit import once


def model_info(s):
    a = 'bool packed_main244=false;'
    return once(s, a, a+'''
    // Estimates only. These fields are never serialized to the menu or KV cache.
    double active_ff244 = 0;
    uint64_t index_dim244 = 0, pool_ratio244 = 0;''')


def model_costs(s):
    # d3dadc6. Use the already parsed metadata after the Packed architecture mapping.
    # Resolve missing Swift intervals before the metadata reader counts KV and GDN
    # layers. Explicit GGUF values and per-layer arrays still take precedence.
    s = once(s, 'num("full_attention_interval", 1)',
             'num("full_attention_interval", m.packed_main244 ? 4 : 1)')
    a = 'm.n_expert        = (uint32_t) num("expert_count");'
    return once(s, a, a+'''
    if (m.packed_main244 && m.n_expert) {
        const double expert = double(num("expert_feed_forward_length"));
        const double shared = double(num("expert_shared_feed_forward_length"));
        const double routed = expert * double(std::max<uint64_t>(1, num("expert_used_count")));
        m.active_ff244 = std::max(double(m.n_ff), routed +
            (shared > 0 ? shared : expert * double(num("expert_shared_count"))));
        m.index_dim244 = num("attention.indexer.key_length");
        m.pool_ratio244 = num("attention.compress_ratios");
        const auto ratios = arrs.find(a + "attention.compress_ratios");
        if (ratios != arrs.end()) {
            m.pool_ratio244 = 0;
            for (size_t i = 0; i < m.n_layer && i < ratios->second.size(); ++i) {
                if (ratios->second[i]) {
                    m.pool_ratio244 = ratios->second[i];
                    break;
                }
            }
        }
    }''')


def activity(s):
    # 64655b7. Keep malformed display fields out of the HTTP hook's error path.
    a = "// A message's content: text, or text parts with the images marked."
    s = once(s, a,
             '''std::string feed_string(const json & obj, const char * key) {
    if (!obj.is_object()) return {};
    const auto it = obj.find(key);
    return it != obj.end() && it->is_string() ? it->get<std::string>() : std::string();
}

'''+a)
    for old, new in (
        ('part.value("type", "")', 'feed_string(part, "type")'),
        ('it->value("role", "")', 'feed_string(*it, "role")'),
        ('j.value("type", "") == "response.output_text.delta"', 'feed_string(j, "type") == "response.output_text.delta"'),
        ('j.value("object", "")', 'feed_string(j, "object")'),
        ('item.value("type", "")', 'feed_string(item, "type")'),
        ('j.value("type", "") == "content_block_delta"', 'feed_string(j, "type") == "content_block_delta"'),
        ('j["delta"].value("type", "")', 'feed_string(j["delta"], "type")'),
        ('j["delta"].value("text", "")', 'feed_string(j["delta"], "text")'),
    ):
        s = once(s, old, new)
    s = once(s, '''return "Error: " + (e.is_object() ? e.value("message", e.dump()) : e.is_string() ? e.get<std::string>() : e.dump());''',
             '''const auto message = e.is_string() ? e.get<std::string>() : feed_string(e, "message");
        return "Error: " + (message.empty() ? e.dump(-1, ' ', false, json::error_handler_t::replace) : message);''')
    return once(s, '        const bool stream = buf.rfind("data:", 0) == 0 || buf.rfind("event:", 0) == 0;',
                r'''        // A long prefill may send blank lines and SSE comments before the first event.
        buf.erase(0, buf.find_first_not_of(" \t\r\n"));
        if (buf.empty()) return;
        const bool stream = buf.front() == ':' || buf.rfind("data:", 0) == 0 || buf.rfind("event:", 0) == 0;''')


def requests(s):
    # 01b0b1b. This is the title's single-line request file, not the Link protocol.
    return once(s, '    std::ifstream(path) >> line;', r'''    {
        std::ifstream in(path);
        if (!in) return {};
        std::getline(in, line);
        if (in.bad() || (in.fail() && !in.eof())) return {};
    }
    const auto last244 = line.find_last_not_of(" \t\r");
    if (last244 == std::string::npos) line.clear();
    else line.resize(last244 + 1);''')


def chat(s):
    # c3cdb74. Do not reuse the upstream patch number occupied by our KV guards.
    return once(s, '    auto               local_time = *std::localtime(&time);',
                '''    std::tm local_time{};
#ifdef _WIN32
    if (localtime_s(&local_time, &time) != 0) return {};
#else
    if (!localtime_r(&time, &local_time)) return {};
#endif''')


def scheduler(s):
    # b8e4263. range-for would still use the throwing operator++ after a good open.
    for folder, name, count in (('this->disk_dir', 'entry', 2), ('dir', 'it', 1)):
        a = f'for (const auto & {name} : std::filesystem::directory_iterator({folder}, ec)) {{'
        if s.count(a) != count:
            raise ValueError('review cache directory scans for '+folder)
        indent = ' ' * (16 if name == 'entry' else 8)
        s = s.replace(a, f'for (std::filesystem::directory_iterator scan244({folder}, ec), end244; '
                         f'!ec && scan244 != end244; scan244.increment(ec)) {{\n'
                         f'{indent}const auto & {name} = *scan244;')

    # a721ca7. Check before the quota sweep as well as after draining stale files.
    # Keep the old entries on an unknown estimate before a destructive sweep.
    a = 'void server_prompt_cache::evict_disk_for('
    s = once(s, a, r'''static bool room_possible244(const std::filesystem::path & dir, uint64_t bytes, uint64_t cached) {
    constexpr uint64_t reserve = 128ull << 20;
    if (bytes > UINT64_MAX - reserve) return false;
    std::error_code ec;
    const auto available = std::filesystem::space(dir, ec).available;
    if (ec || available == static_cast<uintmax_t>(-1)) {
        SRV_WRN("%s", "prompt-cache: cannot estimate free space, keeping entries\n");
        return false;
    }
    const auto need = bytes + reserve;
    if (available >= need || need - available <= cached) return true;
    SRV_WRN("%s", "prompt-cache: keeping entries, insufficient space even after eviction\n");
    return false;
}

'''+a)
    a = '    while (!ps5lm_ssd::fits(disk_size(), incoming_bytes, limit_disk_size)) {'
    s = once(s, a, '''    bool check_space244 = incoming_bytes != 0;
'''+a+'''
        if (check_space244 && !room_possible244(disk_dir, incoming_bytes, disk_size())) return;
        check_space244 = false;''')
    a = '    while (avail < need) {'
    s = once(s, a, r'''    if (avail < need && need - avail > disk_size()) {
        refresh_gauge_atomics();
        SRV_WRN("%s", "prompt-cache: not enough space for a full save, keeping entries\n");
        return false;
    }
'''+a)
    a = '            while (compute_projected_disk_size() > limit_disk_size) {'
    s = once(s, a, '''            bool check_space244 = true;
'''+a+'''
                if (check_space244) {
                    drain_deferred_removals();
                    if (!room_possible244(disk_dir, new_total_est, disk_size())) return false;
                    check_space244 = false;
                }''')
    a = '                while (avail + reclaimed < need) {'
    s = once(s, a, r'''                if (avail < need && need - avail > disk_size()) {
                    SRV_WRN("%s", "prompt-cache: not enough space for an incremental save, keeping entries\n");
                    return false;
                }
                while (avail < need && reclaimed < need - avail) {''')
    # Replacing a matching entry predates the quota sweep. Only query space
    # on the first actual replacement, never on a miss or a deferred save.
    a = '''    if (!defer_mutations) {
        for (auto it = states.begin(); it != states.end();) {
            const int len = it->prompt.tokens.get_common_prefix(prompt.tokens);
            if (len == (int) it->prompt.tokens.size() && are_lora_equal(it->prompt.lora, prompt.lora)) {'''
    guarded = a.replace('        for (', '        bool check_replace244 = true;\n        for (')
    return once(s, a, guarded+'''
                if (check_replace244) {
                    drain_deferred_removals();
                    if (!room_possible244(disk_dir, total_est, disk_size())) return false;
                    check_replace244 = false;
                }''')
