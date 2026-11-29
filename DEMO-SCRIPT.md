# Poledu demo video: setup and script (about 3 minutes)

Deadline: **8:00 PM IST, 29 Nov**. Record by 19:15, upload by 19:30, submit by 19:45.

---

## Part A: set up (about 20 minutes)

### 1. Check the app is running
Open **http://localhost:5057**. If it doesn't load, start it (Mac terminal, in the project folder):

```bash
cd ~/Developer/toggle-wars && SHOW_DEBUG=1 .venv/bin/flask --app app run --port 5057
```

"Address already in use" means it's already running. Just use the link.

### 2. Make the screen clean
- Turn on **Do Not Disturb**: Control Centre (top-right of the menu bar) → Focus → Do Not Disturb.
- In Chrome: **hide the bookmarks bar** (Cmd+Shift+B) and close every tab you don't need.
  Viewers will see your browser.
- Zoom the app to **110–125%** (Cmd and +) so text is readable in the video.

### 3. Pick a theme
Click the **sun/moon button** (top right of the app). Light mode is usually easier to
read on video. Your choice stays on every page.

### 4. Two windows = two visitors
- **Window A:** a normal Chrome window → http://localhost:5057
- **Window B:** an incognito window (Cmd+Shift+N) → http://localhost:5057
- Put them side by side: hover over the green button (top-left of a window) →
  "Tile Window to Left of Screen", then pick the other window for the right.
- Look at the **dark bar at the bottom** of each window. Click **"Become a new visitor"**
  until **A says `control`** and **B says `anonymous`**.

### 5. Add some real content (so it doesn't look empty)
- In **A (control)**: start 2 discussions with a display name, e.g.
  "Why do some countries have many parties and others only two?" and
  "Is it ever right to break an unjust law?" (tag them to a lesson).
- In **B (anonymous)**: start 1 discussion with **Post anonymously** ticked, e.g.
  "Is it normal to change your political views completely?"; add a reply to one of A's.
- In **A**: open the notes sidebar (left) and write one note with a link, e.g.
  `Compare the road example in [[Right and wrong]] with opportunity cost.`
- Open 3 or 4 lessons in A so they get ticks on the home page.

### 6. Open the tabs you'll show (in window A)
1. **http://localhost:5057** (the app)
2. **https://app.flagsmith.com** → project **Poledu** → environment **Development** → **Features**
3. Same site → **Experiments** → "Anonymous posting vs username-only" (the results)
4. **https://github.com/cybertempo/poledu/blob/main/flags.py** (the Flagsmith code)

Check the **Development** environment is selected in Flagsmith. The app reads Development.
**Don't touch `anonymous_posting`**: the running experiment locks it.

### 7. Rehearse once, then record
- **Cmd+Shift+5** → "Record Entire Screen" → **Options** → choose your microphone → **Record**.
- Stop with the stop button in the menu bar. The video saves to your Desktop.
- Aim for about 3 minutes. Speak slowly; it's fine to re-record.

---

## Part B: the script

### 1. The problem (0:00 to 0:20)
**Show:** the home page in window A.

> "Everyone has political opinions, but few of us learn the subjects underneath
> them first. And many people never ask their political questions out loud,
> because of family, work, harassment, and in some places violence. Poledu is
> political education: understand the issue first, then make up your own mind."

### 2. The app (0:20 to 1:00)
**Show:** scroll the colour-coded list of 12 lessons → open one (e.g. *How persuasion
works*) and scroll past the boxes (In this lesson, Key idea, Common misconception,
Check yourself, Try it) → click **Next →** once → open the notes sidebar and show the
linked note → collapse it → click the **Discussions** tab.

> "Twelve short lessons cover politics and what shapes it: ideologies, ethics,
> economics, geography, psychology, propaganda and debate. They explain every side
> and never tell you which to pick. A notes sidebar stays with you, and you can link
> lessons like in Obsidian. And Discussions is its own section for real conversations."

### 3. The question we tested (1:00 to 1:35)
**Show:** both windows side by side. Point at the bottom bars (`control` / `anonymous`).
In **B**, click **Start a discussion** (it says "You can post anonymously"), tick
**Post anonymously**, post, and show it appears as **Anonymous**. In **A**, show the
same form has no checkbox.

> "Our big question: should people be able to post anonymously? It might help people
> ask honest questions, but anonymous political forums are known for trolling. So we
> didn't guess. We tested it with Flagsmith Experimentation. Flagsmith splits visitors
> 50/50. On the left, the control group posts under a name. On the right, the anonymous
> group can hide it."

### 4. How Flagsmith fits (1:35 to 2:05)
**Show:** the `flags.py` tab on GitHub. Scroll slowly past `record_exposure`,
`track_question` and `track_reported`.

> "Every visitor gets a random ID with no personal data. That's their Flagsmith
> identity. When a page shows the variation, we record an exposure. Starting a
> discussion sends `question_posted`, our main metric. When a post is reported, we
> send `post_reported` under the author's ID. That's our guardrail, so we'd see if
> anonymity brings more abuse. The server asks Flagsmith for the group on every post,
> so nobody can fake being in the anonymous group."

### 5. The results, honestly (2:05 to 2:35)
**Show:** the Experiments results tab. Read the numbers on screen; at the last check
they were about **14.7% vs 10.5%, 94% chance to win**.

> "We can't get weeks of real users in a hackathon, so we sent simulated visitors
> through the real pipeline. The rates are our assumptions, and the README says so.
> Flagsmith measured about 15% starting a discussion with anonymity versus about 10.5%
> without, a 94% chance anonymity is better. That's promising, but not conclusive:
> the range still includes zero, and there are too few reports to judge abuse. So our
> decision is: keep it running with real users before rolling it out."

### 6. Flags as live switches (2:35 to 3:00)
**Show:** Flagsmith **Features** tab →
- `anonymity_mode`: change the value `anonymous` → `username` → Save → refresh **B** →
  the form now says "Post under an anonymous username" with a `u/…` name.
- `wiki_links`: switch it off → Save → refresh a lesson → links become plain text.
- Put both back afterwards (`anonymous`, and `wiki_links` on).

> "Flags also change behaviour live, with no redeploy. One flag switches anonymity
> between fully anonymous and Reddit-style usernames: recognisable, but not identifiable,
> and lookalike names are blocked so nobody can impersonate anyone. And every new
> feature ships behind a flag, so if something breaks, we just switch it off."

### 7. Close (3:00 to 3:10)
**Show:** the home page.

> "Poledu: informed without being blindly loyal, sceptical without being cynical.
> Understand the issue first, then make up your own mind. Thanks for watching."

---

## Part C: after recording

1. **Upload to YouTube as Unlisted:** youtube.com → camera icon "+" → Upload video →
   title "Poledu – Flagsmith Hackathon Demo" → "No, it's not made for kids" → Next ×3 →
   **Unlisted** → Save. Copy the link and test it in an incognito window.
2. **Check every teammate is registered** on the hackathon page.
3. **Submit** at https://www.wemakedevs.org/hackathons/flagsmith/submit (sign in first):
   repo `https://github.com/cybertempo/poledu`, your video link,
   track **01: Test Something Real**. Screenshot the confirmation.
4. Problems? Ask in the Flagsmith Discord: https://discord.gg/hFhxNtXzgm
