#pragma once

#include "core/embed/embedder.h"
#include <cstddef>
#include <string>
#include <vector>

namespace purpledb {

struct MockEmbedderOptions {
  std::string model_id{"openai/clip-vit-base-patch32"};
  std::string model_path;  // Optional path to local ONNX weights file
  int dim{512};
  int max_batch{64};
};

/**
 * @brief Mock Multimodal Embedder for Unit Tests.
 *
 * Implements Embedder for fast, offline, deterministic unit testing without
 * requiring neural network weights or network connectivity. In self-contained
 * test environments, it computes deterministic semantic visual-textual projections
 * onto the unit hypersphere matching CLIP dimensionality and normalization constraints.
 */
class MockEmbedder : public Embedder {
 public:
  explicit MockEmbedder(const MockEmbedderOptions& options = MockEmbedderOptions{});
  ~MockEmbedder() override = default;

  std::string model_id() const override { return options_.model_id; }
  int dim() const override { return options_.dim; }
  int max_batch() const override { return options_.max_batch; }

  Status EmbedImages(const std::vector<ImageRef>& images,
                     std::vector<float>* out_matrix) override;

  Status EmbedText(const std::string& text,
                   std::vector<float>* out_vector) override;

 private:
  void ComputeImageProjection(const ImageRef& img, float* out_vec) const;
  void ComputeTextProjection(const std::string& text, float* out_vec) const;

  MockEmbedderOptions options_;
};

// Aliases for backwards compatibility
using LocalEmbedder = MockEmbedder;
using LocalEmbedderOptions = MockEmbedderOptions;

}  // namespace purpledb
