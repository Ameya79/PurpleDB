#include "core/storage/env.h"
#include "core/storage/filename.h"
#include "core/query/query_engine.h"
#include "core/embed/mock_embedder.h"
#include "core/util/test_harness.h"
#include "purpledb/db.h"

namespace purpledb {

TEST(LockTest, ExclusiveLockPreventsSecondOpen) {
  Env* env = Env::Default();
  std::string dbname = "test_exclusive_lock_db";
  env->DeleteDir(dbname);

  Options options;
  options.create_if_missing = true;

  std::unique_ptr<DB> db1;
  Status s = DB::Open(options, dbname, &db1);
  ASSERT_STATUS_OK(s);
  ASSERT_TRUE(db1 != nullptr);

  // A second open on the same directory must fail fast
  std::unique_ptr<DB> db2;
  Options options2;
  options2.create_if_missing = false;
  Status s2 = DB::Open(options2, dbname, &db2);
  ASSERT_FALSE(s2.ok());
  ASSERT_TRUE(s2.ToString().find("locked") != std::string::npos ||
              s2.ToString().find("violation") != std::string::npos);

  // Close db1
  db1.reset();

  // Now opening db2 must succeed
  Status s3 = DB::Open(options, dbname, &db2);
  ASSERT_STATUS_OK(s3);
  ASSERT_TRUE(db2 != nullptr);

  db2.reset();
  env->DeleteDir(dbname);
}

TEST(LockTest, QueryEngineLockExclusive) {
  Env* env = Env::Default();
  std::string dbname = "test_exclusive_lock_qe";
  env->DeleteDir(dbname);

  MockEmbedderOptions opt;
  opt.dim = 16;
  auto embedder = std::make_shared<MockEmbedder>(opt);
  std::unique_ptr<QueryEngine> qe1;
  Status s = QueryEngine::Open(dbname, embedder, &qe1);
  ASSERT_STATUS_OK(s);
  ASSERT_TRUE(qe1 != nullptr);

  // Second QueryEngine open on same path must fail
  std::unique_ptr<QueryEngine> qe2;
  Status s2 = QueryEngine::Open(dbname, embedder, &qe2);
  ASSERT_FALSE(s2.ok());
  ASSERT_TRUE(s2.ToString().find("locked") != std::string::npos ||
              s2.ToString().find("violation") != std::string::npos);

  // Close qe1
  qe1.reset();

  // Reopen should now succeed
  Status s3 = QueryEngine::Open(dbname, embedder, &qe2);
  ASSERT_STATUS_OK(s3);
  ASSERT_TRUE(qe2 != nullptr);

  qe2.reset();
  env->DeleteDir(dbname);
}

}  // namespace purpledb
