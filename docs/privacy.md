# Privacy

git-into-gsoc runs on your own computer. It has no online service of its own and no account system, it collects no analytics, and the project never receives anything about you unless you choose to send it. This applies to the command line, the assistant server, the plugins, and the skill alike.

## What it reads from the internet

Only public data, from these places:

| Service | What the tool asks for |
|---|---|
| summerofcode.withgoogle.com | The program timeline and the list of accepted organizations |
| api.gsocorganizations.dev | Past years' organizations and project titles |
| api.github.com | Public repositories, issues, pull requests, and labels you ask about, and the public profile of a GitHub username you give it |
| commits.ecosyste.ms | Public commit counts for a repository |
| Each organization's own ideas page | The page the organization published for GSoC. A page kept as a Google Doc is read through its export link on docs.google.com |
| raw.githubusercontent.com | Ideas and wiki pages that an organization keeps in a GitHub repository |
| A GitLab server, such as gitlab.com, gitlab.gnome.org, or invent.kde.org | When you check a GitLab issue link: that issue, its labels, assignees, and merge requests. When `proposal` checks your draft: up to five merge requests your draft links to, to see whether they were merged (`--no-verify` skips this). Your draft itself is never sent |

Each service sees a normal web request from your computer: your IP address and what was asked for, such as an organization or repository name. The tool never posts, comments, opens pull requests, or changes anything on any of them.

## Installing and updating

The one-line install command downloads the installer script from raw.githubusercontent.com. The installer reads the latest release from api.github.com and github.com, and downloads the package from pypi.org, where it also checks who published it. If you agree to install uv, it downloads uv from astral.sh. The plugins and the one-click install buttons start the assistant server through uv, which asks pypi.org for the newest release each time it starts. Some assistant apps also show the server's icon, which they load from the project's website, gitintogsoc.me. None of these requests carry your GitHub token or anything about you beyond a normal web request.

## Your GitHub token

A token is optional. If you have one (in `GITHUB_TOKEN`, `GH_TOKEN`, `GIG_GITHUB_TOKEN`, or from `gh auth token`), the tool sends it only to GitHub's API, to raise the request limit. It is never written to a file, printed, or sent anywhere else. Public data needs no token scopes.

A GitLab token (`GITLAB_TOKEN` or `GIG_GITLAB_TOKEN`) is optional too. If you set one, it is sent only to the GitLab server it belongs to (`GITLAB_HOST`, `gitlab.com` by default), to read issue comments that GitLab hides without a sign-in.

## What it saves on your computer

- **A cache** of the public responses above, so repeated questions are fast and stay within GitHub's limits. Old entries are deleted automatically.
- **Your progress file**, only when you or your assistant save something: your profile (for example the technologies you know, your interests, hours per week, and your GitHub username if you add it), the organizations and issues you track, and notes you write.

`git-into-gsoc doctor` prints where both folders are. Delete them at any time. Nothing in them is uploaded.

## Feedback you choose to send

`git-into-gsoc feedback` opens a GitHub issue form in your browser with three facts filled in: the tool version, the Python version, and your operating system's name. Nothing else is added, and nothing is sent until you read the form and press Submit on GitHub, where it becomes a public issue under your account.

## Your AI assistant

When you use git-into-gsoc through an assistant, the assistant sends what you type and the tool's results to its own provider (for example Anthropic, OpenAI, GitHub, or Google), under that provider's privacy terms. git-into-gsoc does not see or store those conversations.

## The website

The website at https://gitintogsoc.me/ counts page views with [GoatCounter](https://www.goatcounter.com/), an open source service. For each view it keeps the page and its title, the page that linked to it, the browser's name, the screen size, and the country. It is also sent whatever follows a question mark in the page's address, such as the tag on a link you followed from a video's description, and keeps the name of that link. It also counts a few clicks by name, such as copying an install command, pressing the start page's button, or opening an organization's ideas page. Nothing you type on the site is sent. It sets no cookies and does not store your IP address, so it cannot follow you from one day to the next. The site works the same with the counter blocked.

The [start page](https://gitintogsoc.me/start/) works out its answer inside your browser. Your four answers are not sent to the project, to GoatCounter, or to anyone else, with one exception. If you answer the home page's first question before that page has finished loading, your browser asks for the start page with that one answer in the address, so GitHub, which hosts the site, receives it in that one request. The start page takes it out of the address before anything is counted. The page keeps your answers, and the organizations it showed you, in the tab's session storage, so a reload or the back button brings them back. Your browser deletes them when you close the tab.

The pages also ask a few other sites for files. Each of those sites sees a normal web request: your IP address, your browser's name, and that you came from gitintogsoc.me. None of them is sent anything you typed. Your browser runs the counting script only while it is byte for byte the one we checked.

| Site | What is requested | When |
|---|---|---|
| fonts.googleapis.com and fonts.gstatic.com (Google Fonts) | The font the text is set in | On every page |
| gc.zgo.at and gitintogsoc.goatcounter.com | GoatCounter's counting script, and the counts it sends | On every page, and when you do one of the counted clicks |
| cdn.jsdelivr.net | Pyodide, a build of Python that runs in the browser, and the libraries it needs | On the start page, when you first click or type in the form, or open the page with answers already given |
| files.pythonhosted.org | Two more Python libraries, from PyPI | On the start page, at the same moment |
| img.shields.io, cursor.com, and kiro.dev | The pictures on the install buttons | On the [assistants page](assistants.md) |

The video pages under https://gitintogsoc.me/videos/ show a picture of the video, served by the site itself. On other pages, a link to a video moment opens the player over that page. Nothing loads from YouTube until you press play or such a link. Then the page loads YouTube's player from youtube-nocookie.com, YouTube's privacy-enhanced mode, and [Google's privacy policy](https://policies.google.com/privacy) applies to what you watch there, as it would on youtube.com. The site counts that you pressed play, a chapter time or a video link, and whether you used the question box on the videos page, never the words you typed in it. The `videos` command and the `gsoc_videos` tool read a list packaged with git-into-gsoc and send nothing anywhere.

The film on the home page is served by the site itself, so playing it asks no other site for anything. Its video file loads only when you press play. The site counts that you pressed play, that the film passed its middle, that it reached the end, and whether you opened its transcript.

## Contact

Questions or concerns: open an issue at <https://github.com/anandkaranubc/git-into-gsoc/issues>. For a security problem, follow [SECURITY.md](../SECURITY.md).
