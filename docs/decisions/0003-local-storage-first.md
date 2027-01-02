# 3. Local folder first, then S3

**Decision.** Develop against a local folder and move to S3 later, using the same layout.

**Why.** It needs no cloud account and tests run quickly. MinIO was considered as a local stand-in
for S3, but its community edition is no longer maintained or published as a Docker image.

**Cost.** S3 behavior such as permissions is not tested until the move.
