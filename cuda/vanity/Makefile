CUDA_ARCH ?= sm_86
NVCC_FLAGS = -O3 -std=c++17 --expt-relaxed-constexpr -arch=$(CUDA_ARCH)

.PHONY: all clean self-test self-test-host

all: vanity-evm

vanity-evm: vanity_evm_cuda.cu keccak256.cuh ../secp256k1_gpu.cuh
	nvcc $(NVCC_FLAGS) -o $@ vanity_evm_cuda.cu

self-test: vanity-evm
	./vanity-evm --self-test

# Host-only: compile secp256k1 + keccak without linking CUDA runtime.
self-test-host: vanity_evm_host_test
	./vanity_evm_host_test

vanity_evm_host_test: vanity_evm_host_test.cpp keccak256.cuh ../secp256k1_gpu.cuh
	g++ -O2 -std=c++17 -o $@ vanity_evm_host_test.cpp

clean:
	rm -f vanity-evm vanity_evm_host_test
