#!/usr/bin/env bash
set -euo pipefail
source .venv/bin/activate
mkdir -p .build
cd .build
rev=18ad9f57c8bda26bce75667b8e4a28c879ca4b02
if ! test -d bt; then
 git init -q bt
 git -C bt fetch -q --depth 1 https://github.com/burr-tools/burr-tools "$rev"
 git -C bt checkout -q FETCH_HEAD
fi
test "$(git -C bt rev-parse HEAD)" = "$rev"
for dep in manifold pugixml; do
  url=$(awk '/^source_url =/{print $3}' bt/subprojects/$dep.wrap)
  sum=$(awk '/^source_hash =/{print $3}' bt/subprojects/$dep.wrap)
  if ! test -d "$dep"; then
    curl -fLsS "$url" -o "$dep.tar.gz"
    echo "$sum  $dep.tar.gz" | sha256sum -c -
    mkdir "$dep"; tar xf "$dep.tar.gz" -C "$dep" --strip-components 1
  fi
done
cmake -S manifold -B mf -G Ninja -DMANIFOLD_CBIND=OFF -DMANIFOLD_TEST=OFF -DMANIFOLD_PAR=OFF -DMANIFOLD_PYBIND=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_BUILD_TYPE=Release
cmake --build mf -j 8
mkdir -p obj
flags="-O2 -fPIC -std=c++20 -DNDEBUG -Ibt/src -Ipugixml/src -Imanifold/include -Imf/include $(python -m pybind11 --includes)"
export flags
{ sed -n '/^tools_src =/,/^gui_src =/p' bt/meson.build | sed -n "s|.*'\(src/.*cpp\)'.*|bt/\1|p"; echo pugixml/src/pugixml.cpp; ls bt/src/python/*.cpp; } | xargs -P 8 -n 1 bash -c 'set -e; out=obj/$(basename "$0").o; if ! test "$out" -nt "$0"; then g++ $flags -c "$0" -o "$out"; fi'
g++ -shared -o burrtools.so obj/*.o "$(find mf -name libmanifold.a | head -1)" -lz -pthread
python -c "import burrtools; print(burrtools.__doc__)"
