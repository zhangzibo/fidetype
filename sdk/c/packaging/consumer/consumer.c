/* Check the loaded library against the version discovered by find_package. */
#if defined(__linux__)
#define _GNU_SOURCE
#endif
#include <fidetype.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif

/* ft_version returns a static string. Confirm the located export belongs to the
 * provider called by the linked executable, even on systems with import thunks. */
static int report_loaded_library(const char *version) {
    typedef const char *(*version_fn)(void);
#ifdef _WIN32
    HMODULE module = GetModuleHandleW(L"fidetype_c.dll");
    version_fn provider = module ? (version_fn)GetProcAddress(module, "ft_version") : NULL;
    wchar_t path[32768];
    char utf8[3 * 32768];
    DWORD length = module ? GetModuleFileNameW(module, path, 32768) : 0;
    if (!provider || provider() != version || length == 0 || length >= 32768 ||
        !WideCharToMultiByte(CP_UTF8, 0, path, -1, utf8, sizeof utf8, NULL, NULL)) {
        return 0;
    }
    printf("loaded-library=%s\n", utf8);
#else
    void *symbol = dlsym(RTLD_DEFAULT, "ft_version");
    Dl_info info;
    if (!symbol || ((version_fn)symbol)() != version || !dladdr(symbol, &info) || !info.dli_fname) {
        return 0;
    }
    printf("loaded-library=%s\n", info.dli_fname);
#endif
    return 1;
}

int main(int argc, char **argv) {
    const char *header = "{\"type\":\"header\",\"spec_version\":\"0.1\","
                         "\"source\":\"generated\",\"vocab\":[\"_\",\"a\"],"
                         "\"vocab_type\":\"char\",\"blank_id\":0,\"frame_period\":0.04}";
    const char *frame = "{\"type\":\"frame\",\"t\":0,\"log_probs\":[null,0]}";
    const char *version = ft_version();
    FtValidator *validator = NULL;
    FtStreamEvent event;
    if (argc != 2) {
        fputs("usage: package_consumer EXPECTED_SDK_VERSION\n", stderr);
        return 2;
    }
    if (version == NULL || strcmp(version, argv[1]) != 0) {
        fprintf(stderr, "SDK version mismatch: expected %s, loaded %s\n",
                argv[1], version ? version : "(unknown)");
        return 1;
    }
    if (ft_validator_new(&validator) != FT_STATUS_OK) {
        fputs("validator creation failed\n", stderr);
        return 1;
    }
    int ok = ft_validator_push(validator, header, &event) == FT_STATUS_OK
             && event.kind == FT_EVENT_KIND_HEADER && event.vocab_size == 2
             && ft_validator_push(validator, frame, &event) == FT_STATUS_OK
             && event.kind == FT_EVENT_KIND_FRAME && event.n_row == 2
             && ft_validator_push(validator, "{\"type\":\"end\"}", &event) == FT_STATUS_OK
             && event.kind == FT_EVENT_KIND_END;
    ft_validator_free(validator);
    if (!ok) {
        fputs("generated stream failed the C ABI check\n", stderr);
        return 1;
    }
    printf("Fidetype %s accepted the generated two-symbol frame\n", version);
    if (!report_loaded_library(version)) {
        fputs("could not identify the loaded SDK library\n", stderr);
        return 1;
    }
    return 0;
}
