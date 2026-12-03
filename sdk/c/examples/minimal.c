/* Minimal use of the Fidetype C API.
 *
 * 1. Load a trust-core bundle and decide commit / offer / withhold for two n-best lists.
 * 2. Pass trust_decision events to a decision tracker and print what a consumer may act on.
 *
 * Build: see sdk/c/README.md. Run: ./minimal  (exit code 0 means every check passed)
 */
#include <stdio.h>
#include <string.h>

#include "fidetype.h"

/* A small bundle (schema fidetype.trust-core/0.1) without a conformal set. */
static const char *BUNDLE =
    "{\"schema\":\"fidetype.trust-core/0.1\",\"config_id\":\"example\",\"guard_id\":\"example\","
    "\"input_kind\":\"nbest\",\"char_temperature\":1.4,\"sentence_temperature\":2.5,"
    "\"use_guard\":true,\"final_attempt\":true,\"commit_score\":null,\"offer_gates\":[],"
    "\"commit_gate\":{\"max_guard_risk\":1,\"min_chars\":1,\"min_words\":0},"
    "\"conformal\":{\"mode\":\"conditional\",\"q\":\"nan\",\"score\":\"lac\"},"
    "\"guard\":{\"combine\":\"max\",\"consistency_k\":8,\"low_conf_threshold\":0.6,"
    "\"w_consistency\":1,\"w_evidence\":1},"
    "\"policy\":{\"abstain_risk\":0.95,\"commit_max_risk\":0.7,\"commit_max_set\":null,"
    "\"commit_p\":0.55,\"final_fallback\":\"offer\",\"offer_max_k\":2}}";

static int fail(const char *what, FtStatus st) {
    const char *msg = ft_last_error();
    fprintf(stderr, "%s failed (status %d): %s\n", what, (int)st, msg ? msg : "(no message)");
    return 1;
}

static const char *action_name(FtAction a) {
    switch (a) {
    case FT_ACTION_COMMIT: return "commit";
    case FT_ACTION_OFFER: return "offer";
    default: return "withhold";
    }
}

static int decide(const FtTrustCore *core, const FtHypothesis *hyps, size_t n, FtAction want) {
    FtDecision d;
    size_t i;
    FtStatus st = ft_trust_core_decide(core, hyps, n, -1, &d);
    if (st != FT_STATUS_OK) return fail("ft_trust_core_decide", st);
    printf("decision: %s (p_top1 %.3f, guard risk %.3f)", action_name(d.action), d.p_top1, d.guard_risk);
    if (d.text) printf(" text \"%s\"", d.text);
    for (i = 0; i < d.n_choices; i++) printf(" [%s]", d.choices[i]);
    printf("\n");
    if (d.action != want) {
        fprintf(stderr, "mismatch: action %s, expected %s\n", action_name(d.action), action_name(want));
        ft_decision_free(&d);
        return 1;
    }
    ft_decision_free(&d);
    return 0;
}

int main(void) {
    FtTrustCore *core = NULL;
    FtTracker *tracker = NULL;
    FtStatus st;
    int errors = 0;
    size_t i;

    printf("fidetype %s\n", ft_version());

    st = ft_trust_core_new(BUNDLE, &core);
    if (st != FT_STATUS_OK) return fail("ft_trust_core_new", st);

    {
        /* One clear candidate: commit. */
        FtHypothesis one[1];
        memset(one, 0, sizeof one);
        one[0].text = "hello world";
        one[0].score = 0.0;
        errors += decide(core, one, 1, FT_ACTION_COMMIT);
    }
    {
        /* Three equal candidates: offer the top two. */
        const char *texts[3] = {"yes", "no", "help"};
        FtHypothesis three[3];
        memset(three, 0, sizeof three);
        for (i = 0; i < 3; i++) {
            three[i].text = texts[i];
            three[i].score = 0.0;
        }
        errors += decide(core, three, 3, FT_ACTION_OFFER);
    }
    ft_trust_core_free(core);

    st = ft_tracker_new(&tracker);
    if (st != FT_STATUS_OK) return fail("ft_tracker_new", st);
    {
        const char *lines[3] = {
            "{\"type\":\"trust_decision\",\"seq\":0,\"utterance\":0,\"is_final\":true,\"action\":\"COMMIT\","
            "\"p_top1\":0.9,\"score_semantics\":\"calibrated_prob\",\"shown\":[\"hello\"]}",
            "{\"type\":\"trust_decision\",\"seq\":1,\"utterance\":1,\"is_final\":true,\"action\":\"OFFER\","
            "\"p_top1\":0.4,\"score_semantics\":\"calibrated_prob\",\"shown\":[\"yes\",\"no\"]}",
            "{\"type\":\"trust_decision\",\"seq\":2,\"utterance\":2,\"is_final\":true,\"action\":\"ABSTAIN\","
            "\"p_top1\":0.1,\"score_semantics\":\"calibrated_prob\",\"shown\":[]}",
        };
        const FtDecisionKind want[3] = {FT_DECISION_KIND_COMMIT, FT_DECISION_KIND_OFFER, FT_DECISION_KIND_ABSTAIN};
        for (i = 0; i < 3; i++) {
            FtHandledDecision h;
            size_t k;
            st = ft_tracker_push(tracker, lines[i], &h);
            if (st != FT_STATUS_OK) {
                errors += fail("ft_tracker_push", st);
                continue;
            }
            printf("event %u: kind %d, forward %s", (unsigned)i, (int)h.kind, h.forward ? "yes" : "no");
            if (h.committed) printf(", type \"%s\"", h.committed);
            for (k = 0; k < h.n_offered; k++) printf(" [%s]", h.offered[k]);
            for (k = 0; k < h.n_errors; k++) printf(" error: %s", h.errors[k]);
            printf("\n");
            if (h.kind != want[i]) {
                fprintf(stderr, "mismatch: event %u has kind %d, expected %d\n", (unsigned)i, (int)h.kind, (int)want[i]);
                errors++;
            }
            ft_handled_decision_free(&h);
        }
    }
    ft_tracker_free(tracker);

    puts(errors ? "FAILED" : "OK");
    return errors ? 1 : 0;
}
