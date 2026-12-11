PRAGMA foreign_keys=ON;
CREATE TABLE profiles (
 title_id TEXT PRIMARY KEY CHECK(length(title_id)=16), name TEXT NOT NULL,
 display_version TEXT NOT NULL, platform TEXT NOT NULL CHECK(platform IN ('Switch','Switch 2')),
 program_index INTEGER NOT NULL CHECK(program_index BETWEEN 0 AND 4095),
 independent_status TEXT NOT NULL CHECK(independent_status='untested'));
CREATE TABLE modules (
 title_id TEXT NOT NULL REFERENCES profiles(title_id), version TEXT NOT NULL,
 module TEXT NOT NULL, build_id TEXT NOT NULL CHECK(length(build_id)=32),
 PRIMARY KEY(title_id,version,module));
CREATE INDEX platform_idx ON profiles(platform,program_index);
