// LLVM libFuzzer target for PurpleDB Table and Block Decoders
#include "core/storage/block.h"
#include "core/storage/format.h"
#include <cstdint>

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size) {
  if (size == 0) return 0;

  // 1. Fuzz Footer parser
  purpledb::Footer footer;
  purpledb::Slice slice(reinterpret_cast<const char*>(data), size);
  footer.DecodeFrom(&slice);

  // 2. Fuzz Block reader and traversal
  purpledb::Block block(reinterpret_cast<const char*>(data), size, false);
  auto it = block.NewIterator();
  if (it) {
    it->SeekToFirst();
    if (it->Valid()) {
      it->Next();
    }
    it->SeekToLast();
    if (it->Valid()) {
      it->Prev();
    }
    it->Seek(purpledb::Slice("probe"));
  }

  return 0;
}
