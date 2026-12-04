#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <pybind11/numpy.h>

#include <cmath>
#include <limits>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "core/embed/mock_embedder.h"
#include "core/pipeline/frame_decoder.h"
#include "core/query/query_engine.h"
#include "purpledb/status.h"

namespace py = pybind11;
using namespace purpledb;

static void ThrowIfError(const Status& s) {
  if (s.ok()) return;
  if (s.IsNotFound()) {
    throw py::key_error(s.ToString());
  } else if (s.IsInvalidArgument()) {
    throw py::value_error(s.ToString());
  } else {
    throw std::runtime_error(s.ToString());
  }
}

static py::bytes ReadPixels(py::buffer buffer, int width, int height, int channels) {
  if (width <= 0 || height <= 0 || channels != 3 ||
      width > std::numeric_limits<int>::max() / channels / height) {
    throw py::value_error("Expected positive RGB frame dimensions");
  }
  const auto size = width * height * channels;
  auto view = py::memoryview(buffer);
  if (view.attr("itemsize").cast<int>() != 1 ||
      view.attr("nbytes").cast<py::ssize_t>() < size) {
    throw py::value_error("Expected a byte buffer large enough for the frame");
  }
  return view.attr("tobytes")();
}

// Trampoline class for purpledb::Embedder to allow Python implementations
class PyEmbedder : public Embedder {
 public:
  using Embedder::Embedder;

  std::string py_model_id{"clip-vit-b-32"};
  int py_dim{512};
  int py_max_batch{64};

  std::string model_id() const override { return py_model_id; }
  int dim() const override { return py_dim; }
  int max_batch() const override { return py_max_batch; }

  Status EmbedImages(const std::vector<ImageRef>& images,
                     std::vector<float>* out_matrix) override {
    py::gil_scoped_acquire acquire;
    try {
      py::object self = py::cast(this, py::return_value_policy::reference);
      py::function fn;
      if (py::hasattr(self, "embed_images")) {
        fn = self.attr("embed_images");
      } else if (py::hasattr(self, "EmbedImages")) {
        fn = self.attr("EmbedImages");
      } else {
        return Status::NotSupported("Python embedder does not implement embed_images");
      }

      py::module_ pil_image = py::module_::import("PIL.Image");
      py::list py_img_list;
      for (const auto& img : images) {
        if (!img.is_file() && img.data() && img.data_size() > 0) {
          py::bytes raw_bytes(reinterpret_cast<const char*>(img.data()), img.data_size());
          py::object pil_img = pil_image.attr("frombytes")(
              "RGB", py::make_tuple(img.width(), img.height()), raw_bytes);
          py_img_list.append(pil_img);
        } else if (img.is_file() && !img.file_path().empty()) {
          py::object pil_img = pil_image.attr("open")(img.file_path());
          py_img_list.append(pil_img);
        } else {
          py::object pil_img = pil_image.attr("new")(
              "RGB", py::make_tuple(224, 224), py::make_tuple(0, 0, 0));
          py_img_list.append(pil_img);
        }
      }

      py::object result = fn(py_img_list);
      py::module_ np = py::module_::import("numpy");
      py::array arr = np.attr("ascontiguousarray")(result, np.attr("float32"));
      py::buffer_info info = arr.request();
      const size_t expected = images.size() * static_cast<size_t>(std::max(0, py_dim));
      if (py_dim <= 0 || static_cast<size_t>(info.size) != expected) {
        return Status::InvalidArgument("Python embed_images returned unexpected array size");
      }
      const float* ptr = static_cast<const float*>(info.ptr);
      out_matrix->assign(ptr, ptr + info.size);
      return Status::OK();
    } catch (const std::exception& e) {
      return Status::Corruption(std::string("Python EmbedImages failed: ") + e.what());
    }
  }

  Status EmbedText(const std::string& text,
                   std::vector<float>* out_vector) override {
    py::gil_scoped_acquire acquire;
    try {
      py::object self = py::cast(this, py::return_value_policy::reference);
      py::function fn;
      if (py::hasattr(self, "embed_text")) {
        fn = self.attr("embed_text");
      } else if (py::hasattr(self, "EmbedText")) {
        fn = self.attr("EmbedText");
      } else {
        return Status::NotSupported("Python embedder does not implement embed_text");
      }

      py::object result = fn(text);
      py::module_ np = py::module_::import("numpy");
      py::array arr = np.attr("ascontiguousarray")(result, np.attr("float32"));
      py::buffer_info info = arr.request();
      if (py_dim <= 0 || static_cast<size_t>(info.size) != static_cast<size_t>(py_dim)) {
        return Status::InvalidArgument("Python embed_text returned unexpected vector size");
      }
      const float* ptr = static_cast<const float*>(info.ptr);
      out_vector->assign(ptr, ptr + info.size);
      return Status::OK();
    } catch (const std::exception& e) {
      return Status::Corruption(std::string("Python EmbedText failed: ") + e.what());
    }
  }
};

class PyPurpleDB {
 public:
  PyPurpleDB(const std::string& db_path,
             bool create_if_missing,
             bool error_if_exists,
             int dim,
             bool enable_hnsw,
             int hnsw_m,
             int hnsw_ef_search,
             double fps,
             py::object custom_embedder_obj = py::none())
      : closed_(false), custom_embedder_py_(custom_embedder_obj) {
    QueryOptions q_opts;
    q_opts.vector_options.kv_options.create_if_missing = create_if_missing;
    q_opts.vector_options.kv_options.error_if_exists = error_if_exists;
    q_opts.vector_options.enable_hnsw = enable_hnsw;
    if (dim <= 0 && custom_embedder_obj.is_none()) {
      throw py::value_error("dim must be positive");
    }
    if (hnsw_m > 0) {
      if (hnsw_m > std::numeric_limits<uint16_t>::max()) {
        throw py::value_error("hnsw_m exceeds maximum supported degree");
      }
      q_opts.vector_options.hnsw_M = static_cast<uint16_t>(hnsw_m);
    }
    if (hnsw_ef_search > 0) {
      q_opts.vector_options.hnsw_efSearch = hnsw_ef_search;
    }
    if (fps > 0.0) {
      q_opts.ingest_options.fps = fps;
    }

    std::shared_ptr<Embedder> embedder = nullptr;
    if (!custom_embedder_obj.is_none()) {
      embedder = custom_embedder_obj.cast<std::shared_ptr<Embedder>>();
    }

    if (!embedder) {
      MockEmbedderOptions emb_opts;
      emb_opts.dim = dim > 0 ? dim : 512;
      embedder = std::make_shared<MockEmbedder>(emb_opts);
    }

    Status s;
    {
      py::gil_scoped_release release;
      s = QueryEngine::Open(db_path, embedder, q_opts, &engine_);
    }
    ThrowIfError(s);
  }

  ~PyPurpleDB() {
    try {
      CloseInternal();
    } catch (...) {
      // Never throw out of C++ destructor.
    }
  }

  std::string AddVideo(const std::string& video_path) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    std::string video_id;
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->AddVideo(video_path, &video_id);
    }
    ThrowIfError(s);
    return video_id;
  }

  size_t AddSyntheticVideo(const std::string& video_id, int count, double fps, int width, int height) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    std::vector<DecodedFrame> frames;
    Status s = FrameDecoder::GenerateSyntheticFrames(count, fps, width, height, &frames);
    ThrowIfError(s);
    size_t moments_count = 0;
    {
      py::gil_scoped_release release;
      s = engine_->AddFrames(video_id, frames, &moments_count);
    }
    ThrowIfError(s);
    return moments_count;
  }

  size_t AddDecodedFrames(const std::string& video_id,
                          py::list frame_buffers,
                          int width,
                          int height,
                          int channels = 3) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    std::vector<DecodedFrame> frames;
    frames.reserve(frame_buffers.size());
    for (size_t i = 0; i < frame_buffers.size(); ++i) {
      py::object item = frame_buffers[i];
      py::buffer buf;
      double ts = static_cast<double>(i);
      if (py::isinstance<py::tuple>(item)) {
        py::tuple t = item.cast<py::tuple>();
        if (t.empty()) throw py::value_error("Empty frame tuple");
        buf = t[0].cast<py::buffer>();
        if (t.size() > 1) {
          ts = t[1].cast<double>();
        }
      } else {
        buf = item.cast<py::buffer>();
      }
      if (!std::isfinite(ts) || ts < 0.0) {
        throw py::value_error("Frame timestamp must be finite and non-negative");
      }
      py::bytes pixels = ReadPixels(buf, width, height, channels);
      DecodedFrame df;
      df.timestamp_sec = ts;
      df.image = ImageRef::FromRgb(reinterpret_cast<const uint8_t*>(PyBytes_AS_STRING(pixels.ptr())), width, height, channels);
      frames.push_back(std::move(df));
    }
    size_t moments_count = 0;
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->AddFrames(video_id, frames, &moments_count);
    }
    ThrowIfError(s);
    return moments_count;
  }

  std::vector<MomentHit> Search(const std::string& query,
                                int top_k,
                                const std::string& video_id,
                                double start_sec,
                                double end_sec) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    QueryFilter filter;
    filter.video_id = video_id;
    filter.start_sec = start_sec;
    filter.end_sec = end_sec;
    std::vector<MomentHit> hits;
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->SearchText(query, top_k, filter, &hits);
    }
    ThrowIfError(s);
    return hits;
  }

  std::vector<MomentHit> SearchByImage(py::buffer rgb_buffer,
                                       int width,
                                       int height,
                                       int channels,
                                       int top_k,
                                       const std::string& video_id,
                                       double start_sec,
                                       double end_sec) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    py::bytes pixels = ReadPixels(rgb_buffer, width, height, channels);
    auto ptr = reinterpret_cast<const uint8_t*>(PyBytes_AS_STRING(pixels.ptr()));
    ImageRef img = ImageRef::FromRgb(ptr, width, height, channels);

    QueryFilter filter;
    filter.video_id = video_id;
    filter.start_sec = start_sec;
    filter.end_sec = end_sec;
    std::vector<MomentHit> hits;
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->SearchByExample(img, top_k, filter, &hits);
    }
    ThrowIfError(s);
    return hits;
  }

  void DeleteVideo(const std::string& video_id) {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->DeleteVideo(video_id);
    }
    ThrowIfError(s);
  }

  DatabaseStats Stats() {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    DatabaseStats st;
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->GetStats(&st);
    }
    ThrowIfError(s);
    return st;
  }

  void Sync() {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->Sync();
    }
    ThrowIfError(s);
  }

  void Vacuum() {
    CheckNotClosed();
    ActiveCall call(active_calls_);
    Status s;
    {
      py::gil_scoped_release release;
      s = engine_->Vacuum();
    }
    ThrowIfError(s);
  }

  void Close() {
    ThrowIfError(CloseInternal());
  }

  bool IsClosed() const {
    return closed_;
  }

 private:
  struct ActiveCall {
    explicit ActiveCall(int& count) : count(count) { ++count; }
    ~ActiveCall() { --count; }
    int& count;
  };
  int active_calls_ = 0;  // Accessed while holding the Python GIL.

  void CheckNotClosed() const {
    if (closed_ || !engine_) {
      throw std::runtime_error("Database is closed");
    }
  }

  Status CloseInternal() {
    if (!closed_ && engine_) {
      if (active_calls_) throw std::runtime_error("Database has active operations");
      closed_ = true;
      std::unique_ptr<QueryEngine> doomed = std::move(engine_);
      Status s;
      if (Py_IsInitialized() && PyGILState_Check()) {
        py::gil_scoped_release release;
        s = doomed->Sync();
        doomed.reset();
      } else {
        s = doomed->Sync();
        doomed.reset();
      }
      if (Py_IsInitialized()) {
        custom_embedder_py_ = py::none();
      }
      return s;
    }
    return Status::OK();
  }

  std::unique_ptr<QueryEngine> engine_;
  bool closed_{false};
  py::object custom_embedder_py_;
};

PYBIND11_MODULE(_purpledb, m) {
  m.doc() = "PurpleDB native C++ engine extension";

  py::class_<MomentHit>(m, "MomentHit")
      .def_readonly("video_id", &MomentHit::video_id)
      .def_readonly("moment_id", &MomentHit::moment_id)
      .def_readonly("start_sec", &MomentHit::start_sec)
      .def_readonly("end_sec", &MomentHit::end_sec)
      .def_readonly("score", &MomentHit::score)
      .def_readonly("thumbnail_path", &MomentHit::thumbnail_path)
      .def_readonly("caption", &MomentHit::caption)
      .def_property_readonly("duration", &MomentHit::duration)
      .def("__repr__", [](const MomentHit& h) {
        std::ostringstream oss;
        oss << "<MomentHit video='" << h.video_id
            << "' moment=" << h.moment_id
            << " range=[" << h.start_sec << "s - " << h.end_sec << "s]"
            << " score=" << h.score << ">";
        return oss.str();
      })
      .def("to_dict", [](const MomentHit& h) {
        py::dict d;
        d["video_id"] = h.video_id;
        d["moment_id"] = h.moment_id;
        d["start_sec"] = h.start_sec;
        d["end_sec"] = h.end_sec;
        d["score"] = h.score;
        d["thumbnail_path"] = h.thumbnail_path;
        d["caption"] = h.caption;
        d["duration"] = h.duration();
        return d;
      });

  py::class_<DatabaseStats>(m, "DatabaseStats")
      .def_readonly("num_videos", &DatabaseStats::num_videos)
      .def_readonly("num_moments", &DatabaseStats::num_moments)
      .def_readonly("num_vectors", &DatabaseStats::num_vectors)
      .def_readonly("disk_size_bytes", &DatabaseStats::disk_size_bytes)
      .def("__repr__", [](const DatabaseStats& s) {
        std::ostringstream oss;
        oss << "<DatabaseStats videos=" << s.num_videos
            << " moments=" << s.num_moments
            << " vectors=" << s.num_vectors
            << " disk_bytes=" << s.disk_size_bytes << ">";
        return oss.str();
      })
      .def("to_dict", [](const DatabaseStats& s) {
        py::dict d;
        d["num_videos"] = s.num_videos;
        d["num_moments"] = s.num_moments;
        d["num_vectors"] = s.num_vectors;
        d["disk_size_bytes"] = s.disk_size_bytes;
        return d;
      });

  py::class_<Embedder, PyEmbedder, std::shared_ptr<Embedder>>(m, "Embedder")
      .def(py::init<>())
      .def_property("model_id",
          [](Embedder* self) -> std::string {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) return py_emb->py_model_id;
            return self->model_id();
          },
          [](Embedder* self, const std::string& val) {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) py_emb->py_model_id = val;
          })
      .def_property("dim",
          [](Embedder* self) -> int {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) return py_emb->py_dim;
            return self->dim();
          },
          [](Embedder* self, int val) {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) py_emb->py_dim = val;
          })
      .def_property("max_batch",
          [](Embedder* self) -> int {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) return py_emb->py_max_batch;
            return self->max_batch();
          },
          [](Embedder* self, int val) {
            auto* py_emb = dynamic_cast<PyEmbedder*>(self);
            if (py_emb) py_emb->py_max_batch = val;
          });

  py::class_<MockEmbedderOptions>(m, "MockEmbedderOptions")
      .def(py::init<>())
      .def_readwrite("dim", &MockEmbedderOptions::dim)
      .def_readwrite("max_batch", &MockEmbedderOptions::max_batch)
      .def_readwrite("model_id", &MockEmbedderOptions::model_id);

  py::class_<MockEmbedder, Embedder, std::shared_ptr<MockEmbedder>>(m, "MockEmbedder")
      .def(py::init<const MockEmbedderOptions&>(), py::arg("options") = MockEmbedderOptions{})
      .def(py::init([](int dim) {
        MockEmbedderOptions opts;
        opts.dim = dim;
        return std::make_shared<MockEmbedder>(opts);
      }), py::arg("dim") = 512)
      .def_property_readonly("model_id", &MockEmbedder::model_id)
      .def_property_readonly("dim", &MockEmbedder::dim)
      .def_property_readonly("max_batch", &MockEmbedder::max_batch)
      .def("embed_text", [](MockEmbedder& self, const std::string& text) {
        std::vector<float> vec;
        Status s = self.EmbedText(text, &vec);
        ThrowIfError(s);
        return vec;
      });

  py::class_<PyPurpleDB>(m, "PurpleDBEngine")
      .def(py::init<const std::string&, bool, bool, int, bool, int, int, double, py::object>(),
           py::arg("db_path"),
           py::arg("create_if_missing") = true,
           py::arg("error_if_exists") = false,
           py::arg("dim") = 512,
           py::arg("enable_hnsw") = true,
           py::arg("hnsw_m") = 16,
           py::arg("hnsw_ef_search") = 64,
           py::arg("fps") = 1.0,
           py::arg("custom_embedder") = py::none())
      .def("add_video", &PyPurpleDB::AddVideo, py::arg("video_path"))
      .def("add_synthetic_video", &PyPurpleDB::AddSyntheticVideo,
           py::arg("video_id"),
           py::arg("count") = 10,
           py::arg("fps") = 1.0,
           py::arg("width") = 224,
           py::arg("height") = 224)
      .def("add_decoded_frames", &PyPurpleDB::AddDecodedFrames,
           py::arg("video_id"),
           py::arg("frame_buffers"),
           py::arg("width"),
           py::arg("height"),
           py::arg("channels") = 3)
      .def("search", &PyPurpleDB::Search,
           py::arg("query"),
           py::arg("top_k") = 5,
           py::arg("video_id") = "",
           py::arg("start_sec") = -1.0,
           py::arg("end_sec") = -1.0)
      .def("search_by_image", &PyPurpleDB::SearchByImage,
           py::arg("rgb_buffer"),
           py::arg("width"),
           py::arg("height"),
           py::arg("channels") = 3,
           py::arg("top_k") = 5,
           py::arg("video_id") = "",
           py::arg("start_sec") = -1.0,
           py::arg("end_sec") = -1.0)
      .def("delete_video", &PyPurpleDB::DeleteVideo, py::arg("video_id"))
      .def("stats", &PyPurpleDB::Stats)
      .def("sync", &PyPurpleDB::Sync)
      .def("vacuum", &PyPurpleDB::Vacuum)
      .def("close", &PyPurpleDB::Close)
      .def("is_closed", &PyPurpleDB::IsClosed)
      .def("__enter__", [](PyPurpleDB* self) { return self; })
      .def("__exit__", [](PyPurpleDB* self, py::object exc_type, py::object exc_val, py::object exc_tb) {
        (void)exc_type;
        (void)exc_val;
        (void)exc_tb;
        self->Close();
      });
}
