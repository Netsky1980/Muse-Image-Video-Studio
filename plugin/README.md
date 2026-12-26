# dsh-muse-image-video-studio

DeepSeek Harness installable Cordis bundle. Adds model-facing tools for the companion Muse Studio Bridge.

The bundle patch inserts `dsh-muse-image-video-studio` into a DSH profile. It registers tools for health, image asset listing/upload, single and batch video jobs, job listing/detail/refresh/retry. It does not call media APIs directly: all provider operations run through the local V1.7-B Bridge, which keeps Meta and Seedance credentials outside Harness tool arguments and conversation history.

See the parent distribution README for installation, the Bridge startup procedure, and the included Agent Skill.
