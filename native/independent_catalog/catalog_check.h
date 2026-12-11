#ifndef NX_CATALOG_CHECK_H
#define NX_CATALOG_CHECK_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
struct nx_catalog_counts {size_t total, switch1, switch2, indexed;};
int nx_catalog_audit(const char *path, struct nx_catalog_counts *out);
#ifdef __cplusplus
}
#endif
#endif
