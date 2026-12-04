#include "core/storage/env.h"
#include "core/storage/filter_block.h"
#include "core/storage/format.h"
#include "core/storage/table.h"
#include "core/storage/wal_reader.h"
#include "core/util/test_harness.h"
#include "core/vector/hnsw.h"
#include "core/vector/vector_segment.h"

#include <random>
#include <vector>

namespace purpledb {

namespace {

class MemorySequentialFile : public SequentialFile {
 public:
  MemorySequentialFile(const std::vector<char>& data) : data_(data), offset_(0) {}

  Status Read(size_t n, Slice* result, char* scratch) override {
    if (offset_ >= data_.size()) {
      *result = Slice();
      return Status::OK();
    }
    size_t available = data_.size() - offset_;
    size_t to_read = (std::min)(n, available);
    std::memcpy(scratch, data_.data() + offset_, to_read);
    *result = Slice(scratch, to_read);
    offset_ += to_read;
    return Status::OK();
  }

  Status Skip(uint64_t n) override {
    offset_ = (std::min)(data_.size(), offset_ + static_cast<size_t>(n));
    return Status::OK();
  }

 private:
  const std::vector<char>& data_;
  size_t offset_;
};

}  // namespace

TEST(DecoderFuzzTest, WalReaderFuzzRandomBytes) {
  std::mt19937 rng(1337);
  for (int iter = 0; iter < 1000; ++iter) {
    size_t len = rng() % 2048;
    std::vector<char> fuzz_data(len);
    for (size_t i = 0; i < len; ++i) {
      fuzz_data[i] = static_cast<char>(rng() & 0xff);
    }

    MemorySequentialFile mem_file(fuzz_data);
    wal::WalReader reader(&mem_file, nullptr, true /*checksum*/, 0);

    Slice record;
    std::string scratch;
    // ReadRecord must never crash or throw regardless of byte entropy
    while (reader.ReadRecord(&record, &scratch)) {
      // If a valid record is extracted, it must point to valid memory
      ASSERT_TRUE(record.data() != nullptr || record.empty());
    }
  }
}

TEST(DecoderFuzzTest, TableFooterAndBlockFuzzRandomBytes) {
  std::mt19937 rng(4242);
  for (int iter = 0; iter < 1000; ++iter) {
    size_t len = (rng() % 1024) + 1;
    std::vector<char> fuzz_data(len);
    for (size_t i = 0; i < len; ++i) {
      fuzz_data[i] = static_cast<char>(rng() & 0xff);
    }

    // 1. Fuzz Footer decode
    Footer footer;
    Slice footer_slice(fuzz_data.data(), fuzz_data.size());
    footer.DecodeFrom(&footer_slice);

    // 2. Fuzz Block decode and iteration
    Block block(fuzz_data.data(), fuzz_data.size(), false);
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
      it->Seek(Slice("fuzz_search_probe"));
    }
  }
}

TEST(DecoderFuzzTest, VectorSegmentReaderFuzzMalformedFiles) {
  Env* env = Env::Default();
  std::string fuzzed_file = "test_fuzz_segment.vec";
  std::mt19937 rng(9999);

  for (int iter = 0; iter < 500; ++iter) {
    size_t len = rng() % 1024;
    std::vector<char> fuzz_data(len);
    for (size_t i = 0; i < len; ++i) {
      fuzz_data[i] = static_cast<char>(rng() & 0xff);
    }

    // Write malformed segment file to disk
    {
      std::unique_ptr<WritableFile> wf;
      if (env->NewWritableFile(fuzzed_file, &wf).ok()) {
        wf->Append(Slice(fuzz_data.data(), fuzz_data.size()));
        wf->Close();
      }
    }

    std::unique_ptr<VectorSegmentReader> reader;
    Status s = VectorSegmentReader::Open(env, fuzzed_file, &reader);
    // If header happens to parse, test reading
    if (s.ok() && reader) {
      std::vector<float> vec;
      reader->ReadVector(0, &vec);
      std::vector<float> all;
      reader->ReadAllVectors(&all);
    }
    env->DeleteFile(fuzzed_file);
  }
}

TEST(DecoderFuzzTest, HnswSnapshotAndFilterBlockMalformedInputs) {
  Env* env = Env::Default();
  std::string snap_file = "test_fuzz_snapshot.hnsw";
  std::mt19937 rng(2026);
  HNSWOptions opts;
  opts.dim = 16;

  for (int iter = 0; iter < 500; ++iter) {
    size_t len = rng() % 512;
    std::vector<char> fuzz_data(len);
    for (size_t i = 0; i < len; ++i) {
      fuzz_data[i] = static_cast<char>(rng() & 0xff);
    }

    {
      std::unique_ptr<WritableFile> wf;
      if (env->NewWritableFile(snap_file, &wf).ok()) {
        wf->Append(Slice(fuzz_data.data(), fuzz_data.size()));
        wf->Close();
      }
    }
    HNSW hnsw(opts);
    hnsw.LoadSnapshot(env, snap_file);
    env->DeleteFile(snap_file);

    FilterBlockReader fbr(nullptr, Slice(fuzz_data.data(), fuzz_data.size()));
    fbr.KeyMayMatch(0, Slice("probe"));
  }
}

}  // namespace purpledb
