// Exercise C++ ownership and errors against the real C library, also in Release builds.
#include "fidetype.hpp"
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>

using namespace fidetype;

template<class T>
constexpr bool single_owner() {
    return !std::is_copy_constructible<T>::value && !std::is_copy_assignable<T>::value &&
           std::is_nothrow_move_constructible<T>::value && std::is_nothrow_move_assignable<T>::value;
}
static_assert(single_owner<TrustCore>() && single_owner<Tracker>() && single_owner<Validator>() &&
              single_owner<Decision>() && single_owner<HandledDecision>(), "owners must be move-only");

int main() {
    try {
        TrustCore core(R"({"schema":"fidetype.trust-core/0.1","commit_gate":{"max_guard_risk":1}})");
        FtHypothesis h{};
        h.text = "hello";
        auto decision = core.decide(&h, 1);
        h.text = "second";
        auto replacement = core.decide(&h, 1);
        replacement = std::move(decision);
        if (core.needs_n_frames() || replacement->action != FT_ACTION_COMMIT ||
            !replacement->text || std::string(replacement->text) != "hello") return 1;

        Tracker tracker;
        auto moved_tracker = std::move(tracker);
        auto invalid = moved_tracker.push("bad JSON");
        auto moved_result = std::move(invalid);
        if (moved_result->kind != FT_DECISION_KIND_INVALID || !moved_result->n_errors) return 2;
        try {
            moved_tracker.push(nullptr);
            return 3;
        } catch (const Error& first) {
            const std::string message = first.what();
            if (first.status() != FT_STATUS_NULL_POINTER || message.empty()) return 4;
            try {
                TrustCore bad("{}");
                return 5;
            } catch (const Error& second) {
                if (second.status() != FT_STATUS_INVALID || first.what() != message) return 6;
            }
        }

        Validator validator;
        if (!validator.last_row().empty()) return 7;
        const auto header = validator.push(R"({"type":"header","spec_version":"0.1","vocab":["a","b"],"vocab_type":"char","blank_id":null,"source":"example","frame_period":0.04,"latency":0,"clock_domain":"trial"})");
        if (header.kind != FT_EVENT_KIND_HEADER || header.vocab_size != 2) return 8;
        validator.push(R"({"type":"frame","t":0,"log_probs":[-0.287682,-1.386294]})");
        const auto first_row = validator.last_row();
        validator.push(R"({"type":"frame","t":0.04,"log_probs":[-1.386294,-0.287682]})");
        if (first_row.size() != 2 || first_row[0] <= first_row[1] ||
            validator.last_row().at(0) >= first_row[0]) return 9;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 10;
    }
}
