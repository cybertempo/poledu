# Poledu

**Political education: understand the issue first, then form your own opinion.**

### ▶ [Watch the demo video](https://youtu.be/tz1zXZ1L_oQ)

Built for the WeMakeDevs × Flagsmith hackathon (Track 1: Test Something Real).
Three parts:

- **Lessons:** short, balanced lessons on politics and the subjects underneath it
  (psychology, ethics, economics, geography, critical thinking). They explain the
  main viewpoints and trade-offs and never tell you which side to pick.
- **Discussions:** a separate section for full discussions: start a thread,
  reply, tag it to a lesson, report abuse.
- **My notes:** a collapsible sidebar on every page for private notes. Link any
  lesson with `[[Lesson title]]`, in notes, posts and lessons alike.

## Why anonymity is the experiment

Many people never ask their political questions in public. They fear arguments
with family, trouble at work, online harassment, and in some places violence.
An anonymous option might let more people ask honestly. But anonymous political
forums are also known for trolling and abuse. So we don't assume anonymity is
good; we test both sides of the trade-off.

## The experiment

**Question:** on political topics, does offering "Post anonymously" get more
people to start a discussion, without bringing more abuse?

| | `control` | `anonymous` |
|---|---|---|
| "Start a discussion" button | Plain | Says you can post anonymously |
| Post and reply forms | Must post under a display name | Can choose to hide their name (see modes below) |

**Two kinds of anonymity**, chosen by the `anonymity_mode` flag (remote config),
with no redeploy:

| `anonymity_mode` | What the anonymous group gets |
|---|---|
| `anonymous` | Posts show "Anonymous". No name is shown or stored. |
| `username` | Reddit-style: pick an anonymous username once (e.g. `u/curious_owl`). It appears on all your anonymous posts, so people can recognise you across discussions without knowing who you are. Usernames are unique, lookalikes (`curious_0wl`, `CuriousOwl`) are refused, and nobody can use one as a display name, so no one can impersonate another poster. |

Each `question_posted` event carries `posted_as` metadata (`name`, `anonymous`
or `username`), so the warehouse also shows how people chose to post.

- **Flag:** `anonymous_posting` (multivariate), visitors split 50/50 by Flagsmith Experimentation
- **Main metric:** `question_posted`: did the visitor start at least one discussion? (should go up)
- **Guardrail metric:** `post_reported`: was one of the visitor's posts reported? (should go down)
- **Remote config:** `anonymity_mode` (`anonymous` or `username`, see above)
- **Release flags / kill switches:** `wiki_links` turns `[[Lesson title]]` into links;
  `notes_sidebar` shows the notes sidebar

## How Flagsmith is used

All Flagsmith code is in [`flags.py`](flags.py):

1. Each visitor gets a random ID in a cookie (no name or email). That ID is the
   Flagsmith identity, so exposures and conversions can be joined.
2. Each page fetches the visitor's flags in one call. Pages that show the
   variation (the "Start a discussion" button or a post form) record an
   **exposure**; Flagsmith de-duplicates them per visitor.
3. Starting a discussion sends `question_posted`; a report sends `post_reported`
   under the post author's identity.
4. The server re-checks the variant on every post, so a hand-made request can't
   post anonymously from the `control` group.
5. If Flagsmith is unreachable, everyone gets `control`, and links and notes are off.

## Run it locally

Needs Python 3.10+.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
SHOW_DEBUG=1 .venv/bin/flask --app app run --port 5057
```

Open http://localhost:5057. `SHOW_DEBUG=1` adds a footer showing your visitor ID,
your experiment version, and a "Become a new visitor" link.

The Flagsmith environment key is read from `FLAGSMITH_ENVIRONMENT_KEY`, or from
`flagsmith.json` (written by `flagsmith init`). It is a client-side key, meant to
be public.

## Simulated traffic

A hackathon is too short to collect real traffic, so
[`scripts/simulate_traffic.py`](scripts/simulate_traffic.py) plays the part of
many visitors. Each one gets the experiment flag (Flagsmith assigns a version
and records the exposure), then asks a question or gets reported with a set
probability:

```bash
.venv/bin/python scripts/simulate_traffic.py --visitors 800
```

**These probabilities are our assumptions, not measurements** (defaults: 10% ask
in `control`, 15% with anonymity, 5% of askers reported in both). The results
show the experiment pipeline and Flagsmith's analysis working end to end; only
real visitors can answer the question itself.

## Writing lessons

Each lesson is a Markdown file in [`lessons/`](lessons/) named `NN-slug.md`. The
first line `# Title` is the lesson title; an optional second line like
`*Economics · 5 minutes*` is shown on the lesson list. Link other lessons with
`[[Title]]`.

Lesson rules: explain ideas and trade-offs, give the strongest version of each
viewpoint, cite a source at the bottom, and never tell the reader what to
conclude. Examples are country-neutral.

## Credits

Claude Code assisted with implementation and review. The team directed the
project and reviewed the final result.
