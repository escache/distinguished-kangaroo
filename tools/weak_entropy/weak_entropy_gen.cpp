#include <cstdint>
#include <iostream>
#include <random>
#include <string>

static void emit_entropy(uint32_t seed) {
    std::mt19937 rg(seed);
    std::uniform_int_distribution<uint16_t> dist(0, 255);
    for (int i = 0; i < 32; ++i) {
        if (i) std::cout << ',';
        std::cout << static_cast<int>(dist(rg));
    }
    std::cout << '\n';
}

static void emit_bytes(uint32_t seed, int skip, int nbytes) {
    std::mt19937 rg(seed);
    std::uniform_int_distribution<uint16_t> dist(0, 255);
    for (int i = 0; i < skip; ++i) {
        (void)dist(rg);
    }
    for (int i = 0; i < nbytes; ++i) {
        if (i) std::cout << ',';
        std::cout << static_cast<int>(dist(rg));
    }
    std::cout << '\n';
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage:\n"
                  << "  weak_entropy_gen <seed>              # 32-byte bx entropy\n"
                  << "  weak_entropy_gen --bytes N --skip S <seed>\n";
        return 1;
    }
    if (std::string(argv[1]) == "--bytes") {
        int nbytes = std::stoi(argv[2]);
        int skip = std::stoi(argv[4]);
        uint32_t seed = static_cast<uint32_t>(std::stoul(argv[5]));
        emit_bytes(seed, skip, nbytes);
        return 0;
    }
    if (std::string(argv[1]) == "--stream") {
        int nbytes = std::stoi(argv[2]);
        uint32_t seed = static_cast<uint32_t>(std::stoul(argv[3]));
        emit_bytes(seed, 0, nbytes);
        return 0;
    }
    for (int i = 1; i < argc; ++i) {
        uint32_t seed = static_cast<uint32_t>(std::stoul(argv[i]));
        emit_entropy(seed);
    }
    return 0;
}
