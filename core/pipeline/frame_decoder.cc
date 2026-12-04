#include "core/pipeline/frame_decoder.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <limits>
#include <memory>
#include <random>
#ifdef _WIN32
#include <process.h>
#include <windows.h>
#else
#include <spawn.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
extern char** environ;
#endif
#include <atomic>
#include <cstdlib>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <sstream>

namespace purpledb {

namespace {
int RunDecoder(const std::vector<std::string>& args) {
#ifdef _WIN32
  std::wstring command;
  for (const auto& arg : args) {
    if (!command.empty()) command += L' ';
    command += L'"';
    size_t slashes = 0;
    for (wchar_t c : std::filesystem::u8path(arg).wstring()) {
      if (c == L'\\') {
        ++slashes;
      } else {
        command.append(c == L'"' ? slashes * 2 + 1 : slashes, L'\\');
        command += c;
        slashes = 0;
      }
    }
    command.append(slashes * 2, L'\\');
    command += L'"';
  }
  STARTUPINFOW startup{};
  startup.cb = sizeof(startup);
  PROCESS_INFORMATION process{};
  if (!CreateProcessW(std::filesystem::u8path(args.front()).c_str(), command.data(),
                      nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr,
                      &startup, &process)) return -1;
  CloseHandle(process.hThread);
  DWORD code = 1;
  WaitForSingleObject(process.hProcess, INFINITE);
  GetExitCodeProcess(process.hProcess, &code);
  CloseHandle(process.hProcess);
  return static_cast<int>(code);
#else
  std::vector<char*> argv;
  for (const auto& arg : args) argv.push_back(const_cast<char*>(arg.c_str()));
  argv.push_back(nullptr);
  pid_t pid;
  if (posix_spawnp(&pid, argv[0], nullptr, nullptr, argv.data(), environ)) return -1;
  int status;
  while (waitpid(pid, &status, 0) < 0) {
    if (errno != EINTR) return -1;
  }
  return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
#endif
}
}  // namespace

FrameDecoder::FrameDecoder(Env* env, const FrameDecoderOptions& options)
    : env_(env ? env : Env::Default()), options_(options) {}

std::string FrameDecoder::ResolveFFmpegPath() const {
  if (!options_.ffmpeg_binary.empty() && env_->FileExists(options_.ffmpeg_binary)) {
    return options_.ffmpeg_binary;
  }

  // Check environment variable
  const char* env_path = std::getenv("PURPLEDB_FFMPEG_PATH");
  if (env_path && env_->FileExists(env_path)) {
    return std::string(env_path);
  }

  // Check known locations
  std::vector<std::string> candidates = {
    "/usr/bin/ffmpeg",
    "/usr/local/bin/ffmpeg",
    "/opt/homebrew/bin/ffmpeg"
  };

  for (const auto& candidate : candidates) {
    if (env_->FileExists(candidate)) {
      return candidate;
    }
  }

  // Default to PATH lookup
#ifdef _WIN32
  const char* path = std::getenv("PATH");
  std::istringstream paths(path ? path : "");
  std::string entry;
  while (std::getline(paths, entry, ';')) {
    while (!entry.empty() && (entry.front() == '"' || entry.front() == ' ')) entry.erase(entry.begin());
    while (!entry.empty() && (entry.back() == '"' || entry.back() == ' ')) entry.pop_back();
    if (entry.empty()) continue;
    auto binary = std::filesystem::u8path(entry) / "ffmpeg.exe";
    if (binary.is_absolute() && env_->FileExists(binary.u8string())) return binary.u8string();
  }
  return {};
#else
  return "ffmpeg";
#endif
}

Status FrameDecoder::ExtractFrames(const std::string& video_path,
                                   std::vector<DecodedFrame>* out_frames) const {
  if (!out_frames) {
    return Status::InvalidArgument("out_frames cannot be nullptr");
  }
  out_frames->clear();

  if (!env_->FileExists(video_path)) {
    return Status::NotFound("Video file not found: " + video_path);
  }

  if (video_path.size() >= 6 && video_path.substr(video_path.size() - 6) == ".synth") {
    return GenerateSyntheticFrames(10, options_.fps, options_.scale_width, options_.scale_height, out_frames);
  }

  std::string ffmpeg_bin = ResolveFFmpegPath();

  if (ffmpeg_bin.empty()) return Status::NotFound("FFmpeg executable unavailable");
  std::error_code ec;
  auto parent = options_.temp_dir.empty() ? std::filesystem::temp_directory_path(ec)
                                          : std::filesystem::u8path(options_.temp_dir);
  if (ec) return Status::IOError("Cannot locate temporary directory");
  std::filesystem::create_directories(parent, ec);
  if (ec) return Status::IOError("Cannot create temporary directory");
  std::filesystem::path dir;
  bool created = false;
  static std::atomic<uint64_t> seq{0};
#ifdef _WIN32
  const uint64_t pid = static_cast<uint64_t>(_getpid());
#else
  const uint64_t pid = static_cast<uint64_t>(::getpid());
#endif
  for (int attempt = 0; attempt < 16 && !created; ++attempt) {
    const uint64_t token = seq.fetch_add(1, std::memory_order_relaxed);
    dir = parent / ("purpledb-frames-" + std::to_string(pid) + "-" +
                    std::to_string(std::random_device{}()) + "-" + std::to_string(token));
#ifdef _WIN32
    created = std::filesystem::create_directory(dir, ec);
#else
    created = mkdir(dir.c_str(), 0700) == 0;
#endif
  }
  if (!created) return Status::IOError("Cannot create private frame directory");
  auto owner = std::shared_ptr<std::filesystem::path>(new std::filesystem::path(dir),
      [](std::filesystem::path* path) {
        std::error_code error;
        std::filesystem::remove_all(*path, error);
        delete path;
      });
  std::string tmp_dir = dir.u8string();
  auto input = std::filesystem::absolute(std::filesystem::u8path(video_path), ec);
  if (ec) return Status::InvalidArgument("Invalid input path");
  std::ostringstream filter;
  filter << "fps=" << options_.fps << ",scale=" << options_.scale_width << ":" << options_.scale_height;
  int ret = RunDecoder({ffmpeg_bin, "-nostdin", "-protocol_whitelist", "file", "-i", input.u8string(),
                        "-vf", filter.str(), "-q:v", "2", "-loglevel", "error", "-nostats",
                        (dir / "frame_%06d.jpg").u8string()});
  if (ret != 0) {
    return Status::IOError("FFmpeg command failed with return code: " + std::to_string(ret));
  }

  // Read generated frame files
  std::vector<std::string> children;
  Status s = env_->GetChildren(tmp_dir, &children);
  if (!s.ok()) {
    return s;
  }

  std::vector<std::string> frame_files;
  for (const auto& file : children) {
    if (file.find("frame_") == 0 && file.find(".jpg") != std::string::npos) {
      frame_files.push_back(file);
    }
  }
  std::sort(frame_files.begin(), frame_files.end());

  double interval = 1.0 / (options_.fps > 0 ? options_.fps : 1.0);
  for (size_t i = 0; i < frame_files.size(); ++i) {
    std::string full_path = (dir / frame_files[i]).u8string();
    DecodedFrame df;
    df.timestamp_sec = static_cast<double>(i) * interval;
    df.image = ImageRef::FromFile(full_path, owner);
    out_frames->push_back(std::move(df));
  }

  return Status::OK();
}

Status FrameDecoder::GenerateSyntheticFrames(int count,
                                             double fps,
                                             int width,
                                             int height,
                                             std::vector<DecodedFrame>* out_frames) {
  if (!out_frames) {
    return Status::InvalidArgument("out_frames cannot be nullptr");
  }
  out_frames->clear();

  double interval = 1.0 / (fps > 0 ? fps : 1.0);
  if (count < 0 || width <= 0 || height <= 0 || width > std::numeric_limits<int>::max() / 3 / height)
    return Status::InvalidArgument("Invalid synthetic frame dimensions");
  size_t pixel_bytes = static_cast<size_t>(width * height * 3);

  for (int i = 0; i < count; ++i) {
    std::vector<uint8_t> rgb(pixel_bytes);
    // Draw synthetic chromatic gradient based on frame index
    uint8_t r = static_cast<uint8_t>((i * 50) % 256);
    uint8_t g = static_cast<uint8_t>((i * 30 + 100) % 256);
    uint8_t b = static_cast<uint8_t>((255 - i * 40) % 256);

    for (size_t p = 0; p < pixel_bytes; p += 3) {
      rgb[p + 0] = r;
      rgb[p + 1] = g;
      rgb[p + 2] = b;
    }

    DecodedFrame df;
    df.timestamp_sec = static_cast<double>(i) * interval;
    df.image = ImageRef::FromRgbMove(std::move(rgb), width, height, 3);
    out_frames->push_back(std::move(df));
  }

  return Status::OK();
}

}  // namespace purpledb
