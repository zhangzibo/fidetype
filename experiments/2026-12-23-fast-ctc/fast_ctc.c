/* One thread, binary64. Python owns the buffers and supplies the CRT functions. */
typedef double (*unary)(double);
int _fltused = 0;

/* Nonzero emission weights lie in [2^-96, 2^96]. With this invariant a
   nonzero transition (at most three inputs) stays in [2^-996, 2^998].
   Zero therefore means unreachable. Restart in log space if a result
   leaves the safe range, before using that result as an input. */
static inline int unsafe(double p) {
    return p > 0x1p900 || (p != 0. && p < 0x1p-900);
}

/* Every alignment uses every frame, so one correction covers all outputs. */
__declspec(dllexport) int scaled(const double *x, long long frames, int width, int blank,
                               const int *nodes, int count, double *scores) {
    scores[0] = 1.;
    for (long long t = 0; t < frames; ++t) {
        double blank_prob = x[blank];
        for (int i = count - 1; i > 0; --i) {
            int j = 2*i, parent = 2*nodes[j], label = nodes[j+1];
            double emit = scores[j+1], gap = scores[j];
            double enter = emit + scores[parent];
            if (nodes[parent+1] != label) enter += scores[parent+1];
            scores[j+1] = enter * x[label];
            scores[j] = (gap + emit) * blank_prob;
            if (unsafe(scores[j+1]) || unsafe(scores[j])) return 0;
        }
        scores[0] *= blank_prob;
        x += width;
        if (unsafe(scores[0])) return 0;
    }
    return 1;
}

static inline double add(double a, double b, unary exponential, unary log_one_plus) {
    if (a == b) return a + 0x1.62e42fefa39efp-1;  /* log(2), including equal infinities */
    if (a == -__builtin_inf()) return b;
    if (b == -__builtin_inf()) return a;
    double hi = a > b ? a : b, lo = a > b ? b : a;
    return hi + log_one_plus(exponential(lo - hi));
}

/* Nodes are (parent, label). Root 0 holds only the all-blank score.
   Parents precede children, so descending order preserves the previous frame. */
__declspec(dllexport) void forward(const double *x, long long frames, int width, int blank,
                                   const int *nodes, int count, double *scores,
                                   unary exponential, unary log_one_plus) {
    scores[0] = x[blank];
    for (int i = 1; i < count; ++i)
        if (!nodes[2*i]) scores[2*i+1] = x[nodes[2*i+1]];
    for (long long t = 1; t < frames; ++t) {
        x += width;
        for (int i = count - 1; i > 0; --i) {
            int j = 2*i, parent = 2*nodes[j], label = nodes[j+1];
            double emit = scores[j+1], gap = scores[j];
            double enter = add(emit, scores[parent], exponential, log_one_plus);
            if (parent && nodes[parent+1] != label)
                enter = add(enter, scores[parent+1], exponential, log_one_plus);
            scores[j+1] = enter + x[label];
            scores[j] = add(gap, emit, exponential, log_one_plus) + x[blank];
        }
        scores[0] += x[blank];
    }
}
