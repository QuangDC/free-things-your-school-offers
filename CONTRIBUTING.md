# Add your school

You can do all of this on the GitHub website. You only need a free GitHub account.

## Three rules

1. **Free only.** Students or staff get it at no extra cost. Discounts do not count.
2. **Official link only.** The school's own page, or the company's own page. No blogs, no coupon sites.
3. **Your own words.** Do not copy text from the page. Never add passwords, private links, or anything only visible after logging in.

## A new school

1. Open the `schools` folder, then the folder of your country, for example `VN`. The two letters for each country are in [countries.json](countries.json).
2. Choose **Add file → Create new file**. Name it after your school in small letters, for example `can-tho-university.toml`. If your country has no folder yet, type `XX/your-school.toml` with your country's letters.
3. Paste this and fill it in:

```toml
name = "Name of the school in English"
local_name = "Name in your own language"
country = "VN"
website = "https://www.example.edu"

[[offers]]
name = "Microsoft 365"
category = "software"
summary = "Word, Excel, PowerPoint and 1 TB of storage."
who = "All enrolled students"
how = "Sign in with your school email."
limits = "Ends when you graduate."
source = "https://www.example.edu/it/microsoft-365"
checked = 2026-12-30
```

4. Copy the `[[offers]]` block for each further thing. `how` and `limits` may be left out.
5. Choose **Commit changes → Propose changes → Create pull request**.

An automatic check reads your file and says in plain words if something is missing. You do not need to touch `README.md`, `lists`, `for`, `checks.json` or `data.json`: they update by themselves.

**Categories:** software, cloud, storage, ai, learning, library, news, hardware, transport, health, food, culture, printing, career, other.

**Free for students of many schools?** Those offers live in `schools/any-school.toml`. They can have two more lines: `countries = ["MX"]` when an offer only holds in some countries, and `majors = ["law"]` when it is only for some subjects (`majors = []` means every subject). The short names of the subjects are in [majors.py](majors.py).

The groups by field of study and by need are made from the words in your entry. If something lands in the wrong group, the rules are in [groups.py](groups.py).

## Fix or refresh an entry

Open the file, press the pencil, change it, and set `checked` to today. Opening an old link to see whether it still holds is just as useful as adding a new school.

**Entries marked 🤖** were found by a script. Open the link, correct the details, delete the line `found_by = "script"`, and set `checked` to today.

## Not comfortable with files?

[Open an issue](../../issues/new/choose) and fill in the form. Somebody will add it for you.
