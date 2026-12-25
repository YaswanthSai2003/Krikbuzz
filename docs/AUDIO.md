# Match audio sources

Krikbuzz Live identifies its commentator as an AI voice in the audio panel. The score, ball outcome and match state come from the server. The voice track is a collection of short, pre-generated reactions. It cannot announce arbitrary player statistics.

| File | Origin | Processing |
| --- | --- | --- |
| `frontend/public/commentator.mp3` | Original English cricket script performed with OpenAI Sound using a built-in sports announcer voice. | The phrases were split at quiet gaps, trimmed, levelled and encoded together. `frontend/src/features/audio/library.ts` records their text, start times and durations. |
| `frontend/public/stands.mp3` | Original crowd ambience, cheers and cricket impacts generated with OpenAI Sound for this project. | A crossfaded stadium loop, two crowd reactions and five isolated impacts share one stereo track. |
| `frontend/src/features/audio/stadium.ts` | Web Audio code in this repository. | Schedules the local clips at different levels, with a short delay between a hit and the crowd response. |

No television or radio broadcast clips, commercial songs, voice clones, third-party sample packs, reference auditions or voice model files are included. Generated outputs follow the account's applicable [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/) and [Service Terms](https://openai.com/policies/service-terms/). The tracks were made with Sound. They were never captured from ChatGPT Voice conversations. This source note describes how the files were made and does not grant a separate stock audio licence.

## Playback

Start the server, open **Listen** and choose **Start broadcast**. The headset icon opens the same controls on small screens. The two channels load only on request. The default **Match flow** setting leaves space between routine deliveries. Choose **Every ball** for continuous calls. Select **Highlights only** for boundaries, wickets and innings or match endings. Keep stadium effects on for ball impacts. **Read latest** uses device speech for a full line of text.

To update the calls, use material you have permission to distribute. Update the clip timings and text alongside the audio and keep a short silent gap between clips. Rebuild the client, run the test suite and listen to each outcome. Only new live deliveries trigger calls. Reconnect replay, delayed commentary and the initial score do not play old balls.
