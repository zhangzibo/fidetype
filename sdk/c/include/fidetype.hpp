// Fidetype C++11 wrapper. SPDX-License-Identifier: Apache-2.0
#ifndef FIDETYPE_HPP
#define FIDETYPE_HPP

#include "fidetype.h"

#include <cstddef>
#include <memory>
#include <stdexcept>
#include <vector>

namespace fidetype {

class Error : public std::runtime_error {
public:
    Error(FtStatus status, const char* message) : std::runtime_error(message), status_(status) {}
    FtStatus status() const noexcept { return status_; }

private:
    FtStatus status_;
};

class TrustCore;
class Tracker;

namespace detail {

inline void check(FtStatus status) {
    if (status != FT_STATUS_OK) {
        const char* message = ft_last_error();
        throw Error(status, message ? message : "Fidetype call failed");
    }
}

template<class T, void (*Free)(T*)>
struct Deleter {
    void operator()(T* handle) const noexcept { Free(handle); }
};

// These C structs own strings. Transfer all fields together and clear the source.
template<class T, void (*Free)(T*)>
class Result {
public:
    Result(Result&& other) noexcept : value_(other.value_) { other.value_ = T{}; }
    Result& operator=(Result&& other) noexcept {
        if (this != &other) {
            Free(&value_);
            value_ = other.value_;
            other.value_ = T{};
        }
        return *this;
    }
    ~Result() { Free(&value_); }
    const T* operator->() const noexcept { return &value_; }

private:
    friend class fidetype::TrustCore;
    friend class fidetype::Tracker;
    Result() = default;
    T value_{};
};

} // namespace detail

using Decision = detail::Result<FtDecision, ft_decision_free>;
using HandledDecision = detail::Result<FtHandledDecision, ft_handled_decision_free>;

class TrustCore {
public:
    explicit TrustCore(const char* bundle_json) {
        FtTrustCore* core = nullptr;
        detail::check(ft_trust_core_new(bundle_json, &core));
        core_.reset(core);
    }
    bool needs_n_frames() const noexcept { return ft_trust_core_needs_n_frames(core_.get()); }

    Decision decide(const FtHypothesis* hypotheses, std::size_t count, int64_t n_frames = -1) const {
        Decision result;
        detail::check(ft_trust_core_decide(core_.get(), hypotheses, count, n_frames, &result.value_));
        return result;
    }

private:
    std::unique_ptr<FtTrustCore, detail::Deleter<FtTrustCore, ft_trust_core_free>> core_;
};

class Tracker {
public:
    Tracker() {
        FtTracker* tracker = nullptr;
        detail::check(ft_tracker_new(&tracker));
        tracker_.reset(tracker);
    }
    HandledDecision push(const char* json) {
        HandledDecision result;
        detail::check(ft_tracker_push(tracker_.get(), json, &result.value_));
        return result;
    }

private:
    std::unique_ptr<FtTracker, detail::Deleter<FtTracker, ft_tracker_free>> tracker_;
};

class Validator {
public:
    Validator() {
        FtValidator* validator = nullptr;
        detail::check(ft_validator_new(&validator));
        validator_.reset(validator);
    }
    FtStreamEvent push(const char* json) {
        FtStreamEvent event{};
        detail::check(ft_validator_push(validator_.get(), json, &event));
        return event;
    }
    std::vector<double> last_row() const {
        std::size_t count = 0;
        const double* row = ft_validator_last_row(validator_.get(), &count);
        if (!row) return {};
        return std::vector<double>(row, row + count);
    }

private:
    std::unique_ptr<FtValidator, detail::Deleter<FtValidator, ft_validator_free>> validator_;
};

} // namespace fidetype

#endif // FIDETYPE_HPP
