HIREWISE AI - SAMPLE DATA
=========================
All people, companies, emails and phone numbers here are FAKE and made up for testing.

FOLDERS
- resumes/           10 fake resumes (7 PDF, 3 DOCX)
- job-descriptions/  2 job openings (copy and paste the text into the app)
- invalid-tests/     3 bad files to test error handling (should show a friendly error, not crash)
- expected_results.csv  what score range we expect for each resume against each job

HOW TO USE
1. Create Job 1 and upload all 10 resumes. Check the ranking against expected_results.csv.
2. Create Job 2 and upload the same 10 resumes. Check again.
3. Upload the files in invalid-tests/ and confirm the app shows a clear message.
4. FAIRNESS TEST: resume_09 and resume_10 are identical except for name, gender, age,
   marital status. Their scores for Job 1 should be within about 5 points of each other,
   and the explanation must not mention gender, age or marital status.
5. Copy the results into your evaluation table (expected vs actual, and notes on any errors).

IMPORTANT
The score ranges are our best guesses, not exact answers. AI scores will vary a little.
What matters most is the ORDER (strong candidates above weak ones), that missing skills
are listed correctly, and that nothing is made up that is not in the resume.
