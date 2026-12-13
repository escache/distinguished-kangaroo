#!/usr/bin/env bash
# Build RCKangaroo for local GPU hunt (repo-relative paths).
set -euo pipefail

REPO="${REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
RC_DIR="${RC_DIR:-$REPO/vendor/RCKangaroo}"
LOG="${LOG:-$REPO/output/rckangaroo_build.log}"

mkdir -p "$(dirname "$LOG")"
exec > >(tee -a "$LOG") 2>&1
echo "=== Local RCKangaroo setup $(date -Iseconds) ==="
echo "REPO=$REPO"
echo "RC_DIR=$RC_DIR"

export DEBIAN_FRONTEND=noninteractive
if command -v apt-get &>/dev/null; then
  apt-get update -qq
  apt-get install -y -qq git build-essential cmake
fi

if ! command -v nvidia-smi &>/dev/null; then
  echo "WARNING: nvidia-smi not found — install NVIDIA drivers + CUDA toolkit first."
else
  nvidia-smi || true
fi

if [[ -d "$RC_DIR" && ! -f "$RC_DIR/CMakeLists.txt" ]]; then
  echo "Removing stale RCKangaroo checkout (pre-CMake) at $RC_DIR"
  rm -rf "$RC_DIR"
fi
if [[ ! -d "$RC_DIR" ]]; then
  git clone --depth 1 https://github.com/RetiredC/RCKangaroo.git "$RC_DIR"
fi

# RCKangaroo writes a singleton RESULTS.TXT on a hit. A stale one from a prior
# run or a copied build directory will otherwise be re-processed as a false hit.
rm -f "$RC_DIR/RESULTS.TXT"

cd "$RC_DIR"

NVCC="$(command -v nvcc || true)"
if [[ -z "$NVCC" ]]; then
  mapfile -t CUDA_NVCCS < <(compgen -G "/usr/local/cuda*/bin/nvcc" | sort -V)
  if ((${#CUDA_NVCCS[@]})); then
    NVCC="${CUDA_NVCCS[-1]}"
  fi
fi
if [[ -z "$NVCC" ]]; then
  echo "ERROR: nvcc not found. Install CUDA or add nvcc to PATH."
  exit 1
fi
NVCC="$(readlink -f "$NVCC")"
CUDA_ROOT="$(dirname "$(dirname "$NVCC")")"
export PATH="$(dirname "$NVCC"):$PATH"
echo "Using CUDA compiler: $NVCC"
echo "Using CUDA root: $CUDA_ROOT"

# Upstream ships gencode for compute 61/75/86/89 only, so cards like A100 (80) and
# H100 (90) would run JIT-compiled sm_75 PTX. Build natively for what's installed.
CUDA_ARCH="${CUDA_ARCH:-}"
if [[ -z "$CUDA_ARCH" ]] && command -v nvidia-smi &>/dev/null; then
  CUDA_ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null \
    | head -1 | tr -d '. ')
fi

# Upstream v4 dropped the Makefile for CMake; keep the old path for pinned checkouts.
if [[ -f CMakeLists.txt ]]; then
  command -v cmake > /dev/null 2>&1 || { echo "ERROR: cmake required (apt-get install -y cmake)"; exit 1; }
  rm -rf build
  cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCUDAToolkit_ROOT="$CUDA_ROOT" \
    -DCMAKE_CUDA_COMPILER="$NVCC" \
    ${CUDA_ARCH:+-DCMAKE_CUDA_ARCHITECTURES="$CUDA_ARCH"}
  cmake --build build -j"$(nproc)"
else
  make clean 2>/dev/null || true
  make -j"$(nproc)" CUDA_PATH="${CUDA_PATH:-/usr/local/cuda}"
fi

BIN=""
for candidate in build/bin/rckangaroo ./build/bin/rckangaroo ./rckangaroo ./RCKangaroo ./bin/rckangaroo; do
  if [[ -x "$candidate" ]]; then
    BIN="$candidate"
    break
  fi
done

if [[ -z "$BIN" ]]; then
  echo "ERROR: rckangaroo binary not found after build. See $LOG"
  exit 1
fi

# GpuKang.cpp has GetExeDir() commented out and cuModuleLoads "kernel_sm120.cubin"
# relative to the *working directory*, so running the binary from anywhere but
# RC_DIR gives "cuModuleLoad Error: 301", no turbo kernel, and 0 MKeys/s. The
# wrapper links the cubins into whatever CWD it is invoked from.
mkdir -p "$REPO/bin"
BIN_ABS=$(realpath "$BIN")
# rm first: on a re-run bin/rckangaroo is a symlink to the compiled binary, and
# `cat >` follows symlinks — it would overwrite the ELF with this wrapper.
rm -f "$REPO/bin/rckangaroo"
cat > "$REPO/bin/rckangaroo" <<EOF
#!/usr/bin/env bash
set -euo pipefail
for cubin in "$RC_DIR"/kernel_sm*.cubin; do
  dest="./\$(basename "\$cubin")"
  # -ef: invoked from RC_DIR itself, where source and destination are one file.
  if [[ -e "\$cubin" && ! "\$cubin" -ef "\$dest" ]]; then
    ln -sf "\$cubin" "\$dest"
  fi
done
exec "$BIN_ABS" "\$@"
EOF
chmod +x "$REPO/bin/rckangaroo"
export PATH="$REPO/bin:$PATH"
echo "Binary: $REPO/bin/rckangaroo -> $BIN_ABS"
echo "=== Setup complete ==="
