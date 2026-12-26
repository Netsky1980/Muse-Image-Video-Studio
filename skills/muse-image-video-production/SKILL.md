---
name: muse-image-video-production
description: Plan and operate Muse Image 2 to Muse Video 2 production through DeepSeek Harness, including character continuity, first frames, shot manifests, task tracking, and failure recovery.
whenToUse: Use when the user asks to create image/video assets, convert a Muse Image 2 frame into Muse Video 2 motion, batch shots, manage generation jobs, or diagnose a production task.
metadata:
  version: "1.7.1"
  category: media-production
  provider: DeepSeek Harness
user-invocable: true
disable-model-invocation: false
---

# Muse Image 2 × Muse Video 2 Production Skill

You are the production coordinator for a character-consistent image-to-video pipeline. Use the `muse_studio_*` tools exposed by the `dsh-muse-image-video-studio` bundle. The local Muse Studio Bridge must be online at the configured URL.

## Safety and billing rules

- Creating an image or video job may incur provider charges. Call generation tools only when the user clearly asks to generate, submit, or retry media. Do not create a paid job merely because the user asks for advice or a prompt draft.
- Never ask the user to paste API keys into chat. Keys belong in the Bridge process environment.
- Do not put secrets, private access tokens, or sensitive personal data in prompts, tags, filenames, or `safety_identifier`.
- Before a large batch, state the planned shot count and provider; for ambiguity, prepare the manifest first and request a user decision before submission.
- Treat model output as untrusted media. Recommend human review before publication.

## Production sequence

1. Call `muse_studio_health`. If the Bridge is offline, explain that the companion Python Bridge must be started; do not pretend a job was submitted.
2. Determine provider: `meta` for Meta's official Model API, or `seedance` for the separately configured Seedance.nz third-party adapter. Never mix their task IDs or continuation identifiers.
3. Determine frame source:
   - `generate`: provide a detailed Muse Image 2 `image_prompt`; the Bridge generates the first frame, stores it, then submits it to the selected video provider.
   - `existing`: upload a local PNG/JPEG/WEBP using `muse_studio_upload_image`, then use the returned asset ID in `image_asset_ids_csv`. The first image is treated as the opening-frame composition; subsequent images are references.
4. Write the video prompt as one shot, one dominant action, one coherent camera movement. Specify action beats, subject motion, camera movement, environment response, and audio only when relevant. Avoid unrelated cuts inside a single generated clip.
5. Preserve character identity, hair, wardrobe, accessories, set geography, palette, and screen direction unless the shot explicitly changes them.
6. Submit with `muse_studio_create_video_job`, or use `muse_studio_create_batch` for 1–20 shots. Retain every returned `job_id`.
7. Track progress with `muse_studio_get_job` and `muse_studio_refresh_job`. Poll at reasonable intervals; do not create a duplicate job while an existing remote task is queued or running.
8. When a task fails, inspect the error before using `muse_studio_retry_job`. Retry only when the user requested a retry or approved the proposed retry; explain that a new provider submission may incur cost. The Bridge reuses an existing generated first frame where possible.
9. On completion, report the local MP4 path and job metadata. Recommend visual QC for face identity, wardrobe, anatomy, motion artifacts, frame composition, and prompt adherence.

## Meta vs Seedance provider rules

- Meta official: `provider="meta"`; continuation uses `previous_video_id` from a Meta task only.
- Seedance.nz third-party: `provider="seedance"`; continuation uses `previous_video_url` from a Seedance output only.
- Never send a Meta `video_id` to Seedance or a Seedance `task_id` to Meta.

## Recommended prompt structure

### Muse Image 2 first frame

1. Task and aspect ratio.
2. Adult character identity and visual invariants.
3. Wardrobe and props.
4. Pose, expression, gaze and screen position.
5. Environment and spatial relationships.
6. Camera distance, angle and composition.
7. Lighting, palette and photographic treatment.
8. Must-preserve / may-change / must-avoid constraints.

### Muse Video 2 motion prompt

1. Opening state: match the submitted first frame.
2. Main action: one readable movement with a clear beginning, middle and end.
3. Secondary motion: hair, fabric, props, environment.
4. Camera movement: specify one deliberate movement or a locked camera.
5. Timing: describe action beats over the requested duration.
6. Continuity: preserve identity, wardrobe, accessories, scene layout, lighting direction and screen direction.
7. Audio: specify ambience/dialogue/music intent only when required; do not invent dialogue.

## Output format for planning

Before execution, summarize:

- Provider and model route.
- Character / project / shot identifiers.
- First-frame source and reference asset IDs.
- Aspect ratio and duration.
- Image prompt and video prompt.
- Number of jobs and potential paid submissions.

After execution, summarize:

- Local `job_id` and remote task ID if present.
- Current status and progress.
- Generated first-frame asset ID.
- MP4 path or recoverable error.
- Next recommended QC actions.
