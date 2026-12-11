#include "catalog_check.h"
#include <fstream>
#include <string>
int nx_catalog_audit(const char *path, nx_catalog_counts *out) {
    if (!path || !out) return 1;
    try {
        std::ifstream in(path, std::ios::binary);
        if (!in) return 2;
        nx_catalog_counts result{};
        std::string line, previous;
        while (std::getline(in,line)) {
            if (!line.empty() && line.back()=='\r') line.pop_back();
            if (line.size()!=16 || line<=previous || line.find_first_not_of("0123456789ABCDEF")!=std::string::npos) return 3;
            if (line.compare(0,4,"0100")==0) ++result.switch1;
            else if (line.compare(0,4,"0400")==0) ++result.switch2;
            else return 3;
            if (line.compare(13,3,"000")!=0) ++result.indexed;
            if (++result.total>100000) return 3;
            previous=line;
        }
        if (in.bad() || !in.eof() || !result.total) return 4;
        *out=result;
        return 0;
    } catch (...) {return 5;}
}
