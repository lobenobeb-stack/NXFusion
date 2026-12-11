#include "catalog_check.h"
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    struct nx_catalog_counts c={0,0,0,0};
    if (argc!=2 && argc!=5) return 2;
    if (nx_catalog_audit(argv[1],&c)) {fputs("Invalid catalog\n",stderr);return 1;}
    printf("%zu profiles; %zu Switch; %zu Switch 2; %zu indexed\n",c.total,c.switch1,c.switch2,c.indexed);
    if (argc==5 && (c.total!=strtoul(argv[2],NULL,10)||c.switch2!=strtoul(argv[3],NULL,10)||c.indexed!=strtoul(argv[4],NULL,10))) return 1;
    return 0;
}
