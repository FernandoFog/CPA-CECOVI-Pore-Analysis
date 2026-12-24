# Contributing to CPA – CECOVI Pore Analysis

Researchers, users and developers can help improve CPA by reporting unexpected
measurements, testing image stacks, improving documentation or contributing code.
You can report a problem or ask a question without writing code.

## Ask for help

Search [existing issues](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/issues?q=is%3Aissue),
including closed ones. If you cannot find an answer, [open a question](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/issues/new?title=%5BQuestion%5D%20).
Describe your goal, the step where you got stuck, what you tried and your CPA
version. For installation questions, include your operating system and whether
you used the Windows executable or ran CPA from source.

GitHub Issues is the public support channel. Keep follow-up questions in the
same thread so other users can find the solution. Check screenshots, file paths
and image metadata for private information before posting. Share only data you
have permission to publish.

## Report a bug or an unexpected measurement

[Open a bug report](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/issues/new?title=%5BBug%5D%20)
with a short, specific title. Include the following details when relevant.

- **Environment** — CPA release or commit, operating system and Python version
  if running from source.
- **Reproduction** — numbered steps, input format, slice count, pixel dimensions
  and file ordering. A small synthetic example is especially helpful.
- **Calibration and settings** — pixel size in mm/pixel, slice spacing in mm,
  crop bounds, mask center and margin, threshold and smoothing options.
- **Expected and observed results** — include units, the affected slice or pore
  and how you calculated the expected value. Attach any error message or traceback.
- **Exports** — for STL issues, include the viewer, axis convention and expected
  dimensions. For charts or CSV files, specify the selected filters.

Removing slices can change which pores touch the first or last face of a sample.
If you reduce a stack for a bug report, check that it still reproduces the issue.

## Suggest a feature

[Propose a feature](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/issues/new?title=%5BFeature%5D%20)
by describing the research question, the limitation of the current workflow
and an example of the desired output. For changes to measurement definitions
or connectivity rules, explain how the change would affect existing results.
Discuss major changes in an issue before investing substantial development time.

## Set up a development environment

Fork the [repository](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis)
on GitHub. The following PowerShell example uses Git and Python 3.13 on Windows,
matching the test workflow. Replace `YOUR-USERNAME` with your GitHub username
and choose a branch name for your change.

```powershell
git clone https://github.com/YOUR-USERNAME/CPA-CECOVI-Pore-Analysis.git
Set-Location CPA-CECOVI-Pore-Analysis
git switch -c fix/pore-volume
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Launch the desktop application from the repository root.

```powershell
.\.venv\Scripts\python.exe main.py
```

## Test your changes

Run the full suite from the repository root before and after changing code.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Check that tests are discovered and the run ends with `OK`. GitHub Actions
runs the [test workflow](.github/workflows/tests.yml) on pushes and pull
requests targeting `main`. Report any failures or checks you could not run.

- Keep scientific calculations in [backend_poros](backend_poros/) so they can
  be tested independently of the desktop interface.
- For bug fixes, add a regression case that reproduces the original problem.
  Use [test_algorithms.py](tests/test_algorithms.py) for examples of synthetic
  image stacks and [test_image_analysis.py](tests/test_image_analysis.py)
  for filtering, plotting and export checks.
- Derive reference values independently. For example, six pore pixels in a
  single interior slice at 0.2 mm/pixel and 0.5 mm spacing represent
  `6 × (0.2 mm)² × 0.5 mm = 0.12 mm³` under CPA's volume model.
  Explain numerical tolerances and any changes to expected results.
- For interface changes, describe the manual checks you performed and include
  screenshots when useful.

## Submit a pull request

1. Keep the change focused. Update the relevant documentation and add a note
   under `Unreleased` in [CHANGELOG.md](CHANGELOG.md) for user-visible changes.
2. Review `git status` and `git diff` before staging files. The repository
   ignores new paths by default. If a source or documentation file is missing,
   check it with `git check-ignore -v path/to/file` and adjust `.gitignore`
   narrowly. Keep local datasets, virtual environments and executables out of Git.
3. Commit the intended files and push your branch to your fork with
   `git push -u origin HEAD`.
4. [Open a pull request](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/compare)
   against `FernandoFog/CPA-CECOVI-Pore-Analysis` on `main`. Link the relevant
   issue, summarize the change, explain any effect on scientific results and
   list your verification steps.
5. Follow the automated checks and respond to review comments in the pull request.
   If you used generative AI, describe the tool, its role and how you verified
   the output so the project can maintain an accurate disclosure.

Contribute only material you have the right to share under the project's
[MIT license](LICENSE). Credit the sources of algorithms, data and examples.
