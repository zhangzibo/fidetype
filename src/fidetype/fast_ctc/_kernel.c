/* One thread, binary64. Python owns the buffers. */
typedef double (*unary)(double);
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
int _fltused = 0;
#else
#include <math.h>
#define EXPORT __attribute__((visibility("default")))
#endif

/* One state pair for each distinct prefix. Node 0 has no label emission.
   Its permanently zero nonblank slot also implements the repeat rule. */
typedef struct { int parent, label, skip; } node;
typedef struct { int prefix, skip, suffix; } cut;
_Static_assert(sizeof(double) == 8 && sizeof(int) == 4 && sizeof(long long) == 8,
               "Unexpected numeric ABI");
_Static_assert(sizeof(node) == 12 && sizeof(cut) == 12, "Unexpected structure padding");

static inline void advance(const double *row, int blank, const node *nodes, int count, double *s) {
    for (int i = count - 1; i > 0; --i) {
        int j = 2*i;
        double emit = s[j+1];
        double enter = emit + s[2*nodes[i].parent] + s[2*nodes[i].skip+1];
        s[j+1] = enter * row[nodes[i].label];
        s[j] = (s[j] + emit) * row[blank];
    }
    s[0] *= row[blank];
}

/* Both directions start with 2^960. Divide the larger factor first
   so a small, still significant term is never scaled down on its own. */
static inline double join(double a, double b) {
    return a > b ? (a * 0x1p-960) * b : a * (b * 0x1p-960);
}

/* Save legal entry mass just BEFORE frame t. Reverse nonblank mass
   INCLUDES frame t. This fixes the first emission of the suffix at t. */
EXPORT void scaled(const double *x, long long frames, int width, int blank,
                   const node *left, int n, const node *right, int m,
                   const cut *cuts, int h, double *s, double *entries, double *out) {
    s[0] = 0x1p960;
    for (long long t = 0; t < frames; ++t) {
        double *save = entries + h*t;
        for (int k = 0; k < h; ++k)
            save[k] = s[2*cuts[k].prefix] + s[2*cuts[k].skip+1];
        advance(x + width*t, blank, left, n, s);
    }
    for (int k = 0; k < h; ++k) {
        int j = 2*cuts[k].prefix;
        if (!cuts[k].suffix) out[k] = s[j] + s[j+1];
    }
    if (m == 1) return;
    s += 2*n;
    s[0] = 0x1p960;
    for (long long t = frames; t-- > 0;) {
        advance(x + width*t, blank, right, m, s);
        const double *save = entries + h*t;
        for (int k = 0; k < h; ++k)
            out[k] += join(save[k], s[2*cuts[k].suffix+1]);
    }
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
EXPORT void forward(const double *x, long long frames, int width, int blank,
                    const int *nodes, int count, double *scores,
                    unary exponential, unary log_one_plus) {
#ifndef _WIN32
    /* The freestanding Windows build receives these from the system UCRT. */
    exponential = exp;
    log_one_plus = log1p;
#endif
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
