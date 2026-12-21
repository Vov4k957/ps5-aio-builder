#include "sweep15.hpp"
#include "pool23.hpp"
#include "settings.hpp"
#include <fstream>
#include <iostream>

// Generate the desktop schema directly from the menu used by the title.
int main() {
    const auto choices = profile11::choices24();
    if (choices.size() != 70) {
        std::cerr << "Unexpected number of S24 menu fields\n";
        return 1;
    }
    std::ofstream out("schema.tsv");
    for (const auto & [key, values] : choices) {
        out << key << '\t' << values << '\n';
    }
    out.close();
    return out ? 0 : 1;
}
