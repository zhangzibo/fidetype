// Read a final text decision through the Fidetype C++ wrapper.
#include "fidetype.hpp"
#include <iostream>

int main() {
    try {
        fidetype::Tracker tracker;
        auto decision = tracker.push(R"({"type":"trust_decision","action":"COMMIT","is_final":true,"seq":0,"utterance":0,"shown":["hello"],"p_top1":0.9,"score_semantics":"calibrated_prob"})");
        if (!decision->forward || !decision->committed) return 1;
        std::cout << decision->committed << '\n';
    } catch (const fidetype::Error& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
