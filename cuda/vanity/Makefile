CUDA_ARCH ?= sm_86
NVCC_FLAGS = -O3 -std=c++17 --expt-relaxed-constexpr -arch=$(CUDA_ARCH)

.PHONY: all clean self-test-btc self-test-host-btc self-test-evm self-test-host-evm vanity-btc vanity-evm

all: vanity-btc

vanity-btc: vanity_btc_cuda.cu base58.cuh ../secp256k1_gpu.cuh
	nvcc $(NVCC_FLAGS) -o $@ vanity_btc_cuda.cu

vanity-evm: vanity_evm_cuda.cu keccak256.cuh ../secp256k1_gpu.cuh
	nvcc $(NVCC_FLAGS) -o $@ vanity_evm_cuda.cu

self-test-btc: vanity-btc
	./vanity-btc --self-test

self-test-host-btc: vanity_btc_host_test
	./vanity_btc_host_test

vanity_btc_host_test: vanity_btc_host_test.cpp base58.cuh ../secp256k1_gpu.cuh
	g++ -O2 -std=c++17 -o $@ vanity_btc_host_test.cpp

self-test-evm: vanity-evm
	./vanity-evm --self-test

self-test-host-evm: vanity_evm_host_test
	./vanity_evm_host_test

vanity_evm_host_test: vanity_evm_host_test.cpp keccak256.cuh ../secp256k1_gpu.cuh
	g++ -O2 -std=c++17 -o $@ vanity_evm_host_test.cpp

clean:
	rm -f vanity-btc vanity-evm vanity_btc_host_test vanity_evm_host_test
