/* Exhaustive 32-bit seed scan for the archived five-draw Mother layout.
 * Compile: cc -O3 -std=c11 -o /tmp/mother_scan research/analysis/marsaglia_mother_full_seed_scan.c
 * Usage: /tmp/mother_scan START END
 * END is exclusive; both arguments may be up to 4294967296.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static const int32_t a[8] = {1941,1860,1812,1776,1492,1215,1066,12013};
static const int32_t b[8] = {1111,2222,3333,4444,5555,6666,7777,9272};
static const uint32_t known[17] = {
    0, 1,3,7,8,0x15,0x31,0x4c,0xe0,0x1d3,0x202,
    0x483,0xa7b,0x1460,0x2930,0x68f3,0xc936
};

typedef struct { int16_t m1[10], m2[10]; } Mother;

static void init(Mother *m, uint32_t seed) {
    uint32_t number = seed & 0x7fffffffU;
    uint16_t low = seed & 0xffffU;
    for (int i=0; i<18; ++i) {
        number = 30903U * low + (number >> 16);
        low = (uint16_t)number;
        if (i<9) m->m1[i] = (int16_t)low;
        else m->m2[i-9] = (int16_t)low;
    }
    m->m1[0] = (int16_t)((uint16_t)m->m1[0] & 0x7fffU);
    m->m2[0] = (int16_t)((uint16_t)m->m2[0] & 0x7fffU);
}

static uint32_t draw(Mother *m) {
    int16_t *states[2] = {m->m1, m->m2};
    const int32_t *weights[2] = {a,b};
    for (int j=0; j<2; ++j) {
        int16_t *s = states[j];
        for (int i=9; i>=2; --i) s[i] = s[i-1];
        int64_t total = s[0];
        for (int i=0; i<8; ++i) total += (int64_t)weights[j][i] * s[i+2];
        uint32_t value = (uint32_t)total;
        s[0] = (int16_t)(uint16_t)(value >> 16);
        s[1] = (int16_t)(uint16_t)value;
    }
    return ((uint32_t)(int32_t)m->m1[1] << 16) + (uint32_t)(int32_t)m->m2[1];
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr,"usage: %s START END\n",argv[0]); return 2; }
    uint64_t start = strtoull(argv[1],0,0), end = strtoull(argv[2],0,0);
    if (start >= end || end > (1ULL<<32)) return 2;
    uint64_t counts[17] = {0};
    uint64_t full16 = 0;
    for (uint64_t seed = start; seed < end; ++seed) {
        Mother m;
        init(&m,(uint32_t)seed);
        for (int j=0; j<5; ++j) (void)draw(&m); /* Tier 1 consumes five draws. */
        counts[1]++;
        for (int tier=2; tier<=16; ++tier) {
            uint32_t word=0;
            for (int j=0; j<5; ++j) word=draw(&m);
            uint32_t mask=(1U<<(tier-1))-1;
            if ((word & mask) != (known[tier] & mask)) break;
            counts[tier]++;
            if (tier==16) { full16++; printf("survivor16 %llu\n",(unsigned long long)seed); }
        }
    }
    printf("range %llu %llu full16 %llu\n",(unsigned long long)start,
           (unsigned long long)end,(unsigned long long)full16);
    for (int tier=1; tier<=16; ++tier)
        printf("prefix_%d %llu\n",tier,(unsigned long long)counts[tier]);
    return 0;
}
