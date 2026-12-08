/* Replay the fitted bundle and the same P300 n-best lists as replay.py. */
#include "fidetype.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int replay(FILE *input, FtTrustCore *core) {
    FtHypothesis hypotheses[5] = {0};
    char symbols[5][64], row[256];
    size_t n = 0, decisions = 0;
    while (fgets(row, sizeof row, input)) {
        char *end = strchr(row, '\n');
        if (!end) return 1;
        *end = '\0';
        if (end > row && end[-1] == '\r') end[-1] = '\0';
        if (*row) {
            if (n == 5) return 1;
            char *tab;
            double score = strtod(row, &tab);
            if (tab == row || *tab != '\t' || !isfinite(score) || strlen(tab + 1) >= sizeof symbols[n]) return 1;
            strcpy(symbols[n], tab + 1); /* Empty is the decoder's no-selection candidate. */
            hypotheses[n].text = symbols[n];
            hypotheses[n++].score = score;
        } else {
            FtDecision d;
            if (!n || ft_trust_core_decide(core, hypotheses, n, -1, &d) != FT_STATUS_OK) return 1;
            const char *action = d.action == FT_ACTION_COMMIT ? "commit" :
                                 d.action == FT_ACTION_OFFER ? "offer" : "withhold";
            printf("%s p_top1=%.6f\n", action, d.p_top1);
            ft_decision_free(&d);
            decisions++;
            n = 0;
        }
    }
    return ferror(input) || n != 0 || decisions == 0;
}

int main(int argc, char **argv) {
    if (argc != 2) { fputs("usage: replay_c native.txt\n", stderr); return 1; }
    FILE *input = fopen(argv[1], "r");
    if (!input) { fputs("cannot open replay input\n", stderr); return 1; }
    char bundle[16384];
    FtTrustCore *core = NULL;
    int status = 1;
    if (fgets(bundle, sizeof bundle, input) && strchr(bundle, '\n') &&
        ft_trust_core_new(bundle, &core) == FT_STATUS_OK) {
        status = replay(input, core);
    }
    ft_trust_core_free(core);
    fclose(input);
    if (status) fputs("invalid or incomplete native replay\n", stderr);
    return status;
}
