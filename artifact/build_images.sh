#!/usr/bin/env bash
#
# Builds the TARZAN Docker image for one or more architectures and (optionally)
# exports each image to a compressed tarball that can be distributed and later
# loaded with `docker load`.
#
# Usage (from anywhere):
#   ./artifact/build_images.sh                 # builds arm64 + amd64 and saves both tarballs
#   ./artifact/build_images.sh arm64           # builds only arm64
#   SAVE=0 ./artifact/build_images.sh amd64    # builds only amd64, no tarball
#
# Environment variables:
#   IMAGE_NAME  image repository name           (default: tarzan)
#   TAG         image tag prefix                (default: latest)
#   SAVE        1 = export tarballs, 0 = do not (default: 1)
#   BUILD_JOBS  parallel compile jobs, 0 = all  (default: 0)
#
# Resulting images:   ${IMAGE_NAME}:${TAG}-arm64, ${IMAGE_NAME}:${TAG}-amd64
# Resulting tarballs: artifact/images/${IMAGE_NAME}_${TAG}_<arch>.tar.gz

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

IMAGE_NAME="${IMAGE_NAME:-tarzan}"
TAG="${TAG:-latest}"
SAVE="${SAVE:-1}"
BUILD_JOBS="${BUILD_JOBS:-0}"

if [[ $# -gt 0 ]]; then
    ARCHS=("$@")
else
    ARCHS=(arm64 amd64)
fi

IMAGES_DIR="${SCRIPT_DIR}/images"
mkdir -p "${IMAGES_DIR}"

for arch in "${ARCHS[@]}"; do
    case "${arch}" in
        arm64|amd64) ;;
        *) echo "Unsupported architecture '${arch}' (use arm64 or amd64)"; exit 1 ;;
    esac

    image="${IMAGE_NAME}:${TAG}-${arch}"

    echo "=============================================================="
    echo " Building ${image} (linux/${arch})"
    echo "=============================================================="
    start=$(date +%s)
    docker build \
        --platform "linux/${arch}" \
        --build-arg "BUILD_JOBS=${BUILD_JOBS}" \
        -f "${SCRIPT_DIR}/Dockerfile" \
        -t "${image}" \
        "${REPO_ROOT}"
    echo "Built ${image} in $(( $(date +%s) - start )) s"

    if [[ "${SAVE}" == "1" ]]; then
        tarball="${IMAGES_DIR}/${IMAGE_NAME}_${TAG}_${arch}.tar.gz"
        echo "Saving ${image} to ${tarball}"
        docker save --platform "linux/${arch}" "${image}" | gzip > "${tarball}"
        ( cd "${IMAGES_DIR}" && shasum -a 256 "$(basename "${tarball}")" > "$(basename "${tarball}").sha256" )
        ls -lh "${tarball}"
    fi
done

echo "Done."
