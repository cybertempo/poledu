# Poledu demo video script (about 3 minutes)

## Before you record (15 minutes)

1. **Start the app with the debug bar** (on the Mac, in the project folder):
   `SHOW_DEBUG=1 .venv/bin/flask --app app run --port 5057`
   The bar at the bottom shows each visitor's experiment version, which makes
   the A/B test visible on camera.
2. **Open two browser windows side by side:** one normal, one private/incognito.
   In each, click "Become a new visitor" until one window says
   `experiment version anonymous` and the other says `control`.
3. **Add real content so it doesn't look empty:** from a few different windows,
   start 3 or 4 genuine discussions (e.g. "Why do some countries have many
   parties and others only two?"), with a reply or two. Write one note in the
   sidebar that links a lesson with `[[Right and wrong]]`.
4. **Open these Flagsmith tabs** (Development environment):
   - Experiments → "Anonymous posting vs username-only" (the results)
   - Features → `anonymity_mode` and `wiki_links`
5. **Open `flags.py` in your editor**, scrolled to `record_exposure`.
6. **Record:** Cmd+Shift+5 → "Record Entire Screen" (choose your microphone
   under Options). Zoom the browser to 125% so text is readable.

---

## The script

### 1. The problem (0:00 to 0:20)

**Show:** the Poledu home page.

> "Everyone has political opinions, but few people learn the subjects
> underneath them first. And many people never ask their political questions
> in public, because they fear their family, their job, harassment, and in some
> places violence. Poledu is political education where you understand the
> issue first, then make up your own mind."

### 2. The app (0:20 to 0:55)

**Show:** click a lesson (e.g. *Every policy is a trade-off*), scroll a little;
open the notes sidebar and show your note with its link; click the
Discussions tab.

> "Lessons cover politics and what shapes it: psychology, ethics, economics,
> geography. They explain each viewpoint and its trade-offs, and never tell you
> which side to pick. You can take private notes as you go, and link lessons
> like in Obsidian. And Discussions is its own section, for real conversations
> about what you've learned."

### 3. The question we tested (0:55 to 1:35)

**Show:** the two windows side by side. Point at the debug bars. In the
`anonymous` window, click "Start a discussion", tick "Post anonymously" and
post. Show it appears as "Anonymous".

> "Our big question: should people be allowed to post anonymously? It might
> help people ask honest questions. But anonymous political forums are known
> for trolling. So we didn't guess; we tested it with Flagsmith Experimentation.
> Flagsmith splits visitors 50/50. On the left is the control: you post under a
> name. On the right, the anonymous version: the button says you can post
> anonymously, and you can."

### 4. How Flagsmith fits (1:35 to 2:05)

**Show:** `flags.py`, then briefly `app.py` where `track_question` is called.

> "Each visitor gets a random ID with no personal data. That's their Flagsmith
> identity. When the page shows the variation, we record an exposure. When they
> start a discussion, we send `question_posted`. When a post is reported, we
> send `post_reported` under the author's ID: that's our guardrail, so we'd see
> if anonymity brings more abuse. The server asks Flagsmith for the version
> again on every post, so no one can fake being in the anonymous group."

### 5. The results, honestly (2:05 to 2:40)

**Show:** the experiment results page in Flagsmith.

> "We don't have weeks of real users in a hackathon, so we ran simulated
> visitors through the real pipeline. The rates are our assumptions, and the
> README says so. Flagsmith measured about 13% asking with anonymity versus
> about 10.5% without, with an 86% chance the anonymous version is better. That's
> promising but not conclusive: the range still includes zero, and reports are
> too few to judge. So the decision is: keep running it with real users before
> rolling it out."

### 6. Flags as switches (2:40 to 3:00)

**Show:** in Flagsmith, change `anonymity_mode` from `anonymous` to `username`;
refresh the anonymous window: the checkbox now offers an anonymous username
(`u/...`). Then turn `wiki_links` off and refresh a lesson: the links become
plain text. Put both back.

> "Flags also let us change behaviour live. One flag switches anonymity between
> fully anonymous and Reddit-style usernames, where you're recognisable but not
> identifiable. And every new feature ships behind a flag: if something breaks,
> we switch it off in Flagsmith with no redeploy."

### 7. Close (3:00 to 3:10)

**Show:** the home page again.

> "Poledu: understand the issue first, then make up your own mind. And let
> data, not guesses, decide how we build it. Thanks for watching."

---

## Submission checklist (deadline 8:00 PM IST)

- [ ] Video uploaded (YouTube unlisted or Google Drive set to "anyone with the link")
- [ ] Repo is public: https://github.com/cybertempo/poledu
- [ ] README has setup steps and how Flagsmith is used (done)
- [ ] Every team member registered on the hackathon page
- [ ] Submitted on the hackathon page before 8:00 PM IST
- [ ] Optional: star github.com/Flagsmith/flagsmith (AirPods draw)
