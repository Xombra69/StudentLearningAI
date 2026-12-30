# Test report, step 9 (2026-12-30)

All people and records in these tests were made up, except in the practice restore.

## Summary

| Test | Result |
|---|---|
| Automatic tests | 425 passed |
| Security rules on the real Supabase project | 103 passed, everything rolled back |
| Complete journey through all three roles | Passed, with real AI |
| Practice restore of a real backup | Passed: 286 records and 3 files exactly the same |
| 100 students at once, pages under 1 second | **Passed from half a processor core up. Fails on Render's free plan** |

## Complete journey

In a real browser, starting from an empty college with one administrator. Sign-in was simulated;
the AI was real (`gemini-3.5-flash-lite`).

1. The administrator added a teacher and two students, a course with these people, and an exam.
2. The teacher saved marks. The student could not see them until they were published, and then saw
   only their own.
3. The teacher added an assignment. The AI drafted a class quiz, and the teacher checked and opened it.
4. The student got a notification for each, took the quiz and saw the result after its release.
5. The student added notes, asked a question about them, and got written notes, a practice quiz, a
   schedule and a suggested next step.
6. The other student saw none of this, and nobody could open another role's pages.
7. The administrator saw the totals and the log, and switched the student's account off. The student
   was locked out at once.

The student used a phone-sized window. AI answers took about 5 to 15 seconds.

## Load

The API ran on a laptop with 1,000 made-up students, real sign-in checks and a limited processor.
Each active student opened a new page about every 10 seconds, with everything that page loads.

| Processor | Like Render's | Active students | Half of pages within | 95% within |
|---|---|---|---|---|
| 1 core | $25 plan | 100 | 0.05 s | 0.11 s |
| 0.5 core | $7 plan | 100 | 0.05 s | 0.16 s |
| 0.1 core | Free plan | 10 | 0.04 s | 0.28 s |
| 0.1 core | Free plan | 20 | 0.05 s | 1.22 s |
| 0.1 core | Free plan | 30 | 0.74 s | 5.35 s |
| 0.1 core | Free plan | 45 | 7.78 s | 12.18 s |
| 0.1 core | Free plan | 100 | 23.66 s, some refused | 28.59 s |

If 100 students open the site in the same second, all have their page after 2 s (1 core) or 4 s
(half a core).

These are estimates: Render's processors are probably slower than this laptop's, and the internet
and the distance to Supabase add time. AI requests and file uploads were not part of the load.
Memory (512 MB on the free and $7 plans) was not measured here.

## Backup

`backend/scripts/backup.py` saves all records and uploaded files, and restores them only into an
empty database. Supabase's free plan makes no backups itself. See `backend/README.md`.

## Found and corrected

- Without a setting, the AI model used was also its own backup, so when it was overloaded nothing
  answered. The default is now the model that the live server already uses.

## Security review (step 10, 2026-12-30)

No way was found to get in without an account or to see another person's records. Found and corrected:

- A tiny harmful Word file could use up the server's memory or keep it busy without end. Files are now
  measured before they are opened, and very long ones are refused.
- Browsers are now told what the site may load and contact, not to show it inside another site, and
  not to keep copies of personal records.
- New passwords need at least 10 characters.

What remains: `pillow`, installed with the search model's package, has a known flaw without a fix
(GHSA-rr9w-vmjp-9cg9), which our code does not use. A harmful PDF could still delay other uploads.
Apart from AI requests, there is no limit on how many requests one person sends.

## Not tested

- Push messages on a real phone, and a scheduled reminder arriving on the live site
- Load on the live server itself
- Restoring into a second Supabase project
