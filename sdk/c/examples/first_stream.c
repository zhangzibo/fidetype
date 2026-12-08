/* Write a small generated NTS file and check each event through the C API. */
#include "fidetype.h"
#include <stdio.h>

int main(int argc, char **argv) {
    const char *path = argc == 2 ? argv[1] : "first-c.jsonl";
    const char *lines[] = {
        "{\"type\":\"header\",\"spec_version\":\"0.1\",\"source\":\"generated\","
        "\"vocab\":[\"_\",\"a\"],\"vocab_type\":\"char\",\"blank_id\":0,\"frame_period\":0.04,"
        "\"meta\":{\"device.modality\":\"eeg\",\"decoder.name\":\"generated\",\"decoder.version\":\"1\","
        "\"decoder.causal\":true,\"decoder.calibration_method\":\"none\",\"calibration.applied\":false,"
        "\"data.derived\":true,\"language\":\"en\",\"lm.name\":\"none\"}}",
        "{\"type\":\"frame\",\"t\":0,\"log_probs\":[-1.386294,-0.287682]}",
        "{\"type\":\"frame\",\"t\":0.04,\"log_probs\":[-0.287682,-1.386294]}",
        "{\"type\":\"segment_end\",\"t\":0.04}",
        "{\"type\":\"end\"}"
    };
    FtValidator *validator = NULL;
    if (argc > 2) {
        fputs("usage: first_stream [output.jsonl]\n", stderr);
        return 2;
    }
    if (ft_validator_new(&validator) != FT_STATUS_OK) {
        fprintf(stderr, "validator: %s\n", ft_last_error());
        return 1;
    }
    for (size_t i = 0; i < sizeof lines / sizeof lines[0]; ++i) {
        if (ft_validator_push(validator, lines[i], NULL) != FT_STATUS_OK) {
            fprintf(stderr, "event %zu: %s\n", i, ft_last_error());
            ft_validator_free(validator);
            return 1;
        }
    }
    ft_validator_free(validator);
    FILE *out = fopen(path, "wb");
    if (!out) {
        perror(path);
        return 1;
    }
    for (size_t i = 0; i < sizeof lines / sizeof lines[0]; ++i) {
        if (fprintf(out, "%s\n", lines[i]) < 0) {
            perror(path);
            fclose(out);
            return 1;
        }
    }
    if (fclose(out) != 0) {
        perror(path);
        return 1;
    }
    printf("%s: 2 frames, 5 events accepted\n", path);
    return 0;
}
