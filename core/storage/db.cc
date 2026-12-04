#include "purpledb/db.h"
#include "core/storage/env.h"

namespace purpledb {

Options::Options() : env(Env::Default()) {}

}  // namespace purpledb
