// LLVM libFuzzer target for PurpleDB WAL Decoder
#include "core/storage/env.h"
#include "core/storage/wal_reader.h"
#include <cstdint>
#include <cstring>
#include <vector>

namespace {

class FuzzSequentialFile : public purpledb::SequentialFile {
 public:
  FuzzSequentialFile(const uint8_t* data, size_t size) : data_(data), size_(size), offset_(0) {}

  purpledb::Status Read(size_t n, purpledb::Slice* result, char* scratch) override {
    if (offset_ >= size_) {
      *result = purpledb::Slice();
      return purpledb::Status::OK();
    }
    size_t to_read = (std::min)(n, size_ - offset_);
    std::memcpy(scratch, data_ + offset_, to_read);
    *result = purpledb::Slice(scratch, to_read);
    offset_ += to_read;
    return purpledb::Status::OK();
  }

  purpledb::Status Skip(uint64_t n) override {
    offset_ = (std::min)(size_, offset_ + static_cast<size_t>(n));
    return purpledb::Status::OK();
  }

 private:
  const uint8_t* data_;
  size_t size_;
  size_t offset_;
};

}  // namespace

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size) {
  FuzzSequentialFile file(data, size);
  purpledb::wal::WalReader reader(&file, nullptr, true /*checksum*/, 0);

  purpledb::Slice record;
  std::string scratch;
  while (reader.ReadRecord(&record, &scratch)) {
    // Intentionally drain all decoded records
  }
  return 0;
}
