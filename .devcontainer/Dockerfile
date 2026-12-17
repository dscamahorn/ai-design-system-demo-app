# The dev container image. VS Code builds it for "Reopen in Container", and
# the devcontainer command builds the same file on the Air.
#
# Starts from Microsoft's Node image (Node 22, git, a proper shell, sudo, and
# a non-root "node" user). This project pins the bookworm (Debian 12)
# variant of it. Add the system tools the project needs below.
FROM mcr.microsoft.com/devcontainers/javascript-node:22-bookworm

# The two security scanners the Security rules run before a milestone branch
# is pushed: Semgrep reads the code for known bad shapes, pip-audit checks
# Python packages against the database of known holes. (npm audit comes with
# npm.) They live in the image so every project has them on day one and the
# versions are the same everywhere. uv, the house Python tool, installs each
# one as an isolated tool under /opt/uv and links the commands into
# /usr/local/bin; the three variables on the RUN line tell it where, and are
# set for that one line only so a project's own `uv sync` is unaffected.
# The versions are pinned on purpose: bump them at a two-week review.
#
# The last uv line installs Python 3.14 into /opt/uv/python on purpose.
# Bookworm's own Python is 3.11, which is new enough for the scanners, so
# uv would otherwise never put a Python there. The timelapse skill
# (installed by postCreateCommand) needs 3.12 or newer and expects to find
# one in /opt/uv/python; without this line it tries to download one into
# that root-owned folder and fails with "Permission denied".
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /uvx /bin/
# --python 3.14 pins the Python each scanner runs on, like its version: left
# out, uv takes the newest Python, and Semgrep 1.188.0 crashed on 3.15
# (December 17, 2026, the stack-security skill).
RUN UV_TOOL_DIR=/opt/uv/tools UV_TOOL_BIN_DIR=/usr/local/bin \
    UV_PYTHON_INSTALL_DIR=/opt/uv/python \
    uv tool install --python 3.14 semgrep==1.189.0 \
    && UV_TOOL_DIR=/opt/uv/tools UV_TOOL_BIN_DIR=/usr/local/bin \
    UV_PYTHON_INSTALL_DIR=/opt/uv/python \
    uv tool install --python 3.14 pip-audit==2.10.1 \
    && UV_PYTHON_INSTALL_DIR=/opt/uv/python uv python install 3.14 \
    && chmod -R a+rX /opt/uv

# The third scanner: osv-scanner (Google) checks every lock file in the repo
# (uv.lock, package-lock.json, and others) against the same advisories
# Dependabot uses, on the branch itself and with no GitHub sign-in. It reads
# lock entries for other platforms too, which pip-audit skips (the
# stack-security skill, step 5). It is one program file from Google's GitHub
# release; the checksum check stops the build if the download is not the file
# Google published. Pinned like the others: bump the version and both
# checksums (from the release's osv-scanner_SHA256SUMS) at a two-week review.
ARG OSV_SCANNER_VERSION=2.7.1
ARG OSV_SCANNER_SHA256_AMD64=fb7dab19a8bd9bbe5c3189f09d4b7ee1820c9553a23bac202648a56efd2f6ee8
ARG OSV_SCANNER_SHA256_ARM64=983d22fbad9724514e3fcc6acc83b5fa64c5ffa6b0d9f510028f22c1b223ff81
RUN architecture="$(dpkg --print-architecture)" \
    && if [ "$architecture" = "arm64" ]; then expected_sha256="$OSV_SCANNER_SHA256_ARM64"; else expected_sha256="$OSV_SCANNER_SHA256_AMD64"; fi \
    && curl -fsSL -o /usr/local/bin/osv-scanner \
    "https://github.com/google/osv-scanner/releases/download/v${OSV_SCANNER_VERSION}/osv-scanner_linux_${architecture}" \
    && echo "${expected_sha256}  /usr/local/bin/osv-scanner" | sha256sum -c - \
    && chmod 755 /usr/local/bin/osv-scanner

# agy, the Antigravity CLI (Google), so Antigravity can run inside the
# container the way Claude Code does: with the container's tools and no
# GitHub key. bin/dev on the Air opens it in its "agy" window. It comes as a
# tarball holding one program, "antigravity", installed here as agy. Google
# names the folders and files differently from dpkg ("linux-arm" and
# "cli_linux_arm64" for arm64, "linux-x64" and "cli_linux_x64" for amd64), so
# the RUN line picks both names first. The checksum check stops the build if
# the download is not the file Google published. Pinned like the others, and
# its own updater is turned off with the ENV line, so the version only moves
# when this file does: bump the version, the build number, and both checksums
# (the build number and checksums are in the Homebrew cask antigravity-cli)
# at a two-week review. Its sign-in and settings live in ~/.gemini, which
# devcontainer.json mounts from the Mac, so they survive a rebuild.
ARG AGY_VERSION=1.5.32
ARG AGY_BUILD=6473668667244544
ARG AGY_SHA256_AMD64=e27ebe5049e0dd31d5d7340ac02375e15cacc892e879050343ad2446ffb35a5b
ARG AGY_SHA256_ARM64=81645d3773b58e47a172b714110cc86ac98ff3533d60bd6169b736234817fa32
ENV AGY_CLI_DISABLE_AUTO_UPDATE=true
RUN architecture="$(dpkg --print-architecture)" \
    && if [ "$architecture" = "arm64" ]; then folder="linux-arm"; file="cli_linux_arm64"; expected_sha256="$AGY_SHA256_ARM64"; else folder="linux-x64"; file="cli_linux_x64"; expected_sha256="$AGY_SHA256_AMD64"; fi \
    && curl -fsSL -o /tmp/agy.tar.gz \
    "https://storage.googleapis.com/antigravity-public/antigravity-cli/${AGY_VERSION}-${AGY_BUILD}/${folder}/${file}.tar.gz" \
    && echo "${expected_sha256}  /tmp/agy.tar.gz" | sha256sum -c - \
    && mkdir /tmp/agy \
    && tar -xzf /tmp/agy.tar.gz -C /tmp/agy \
    && install -m 755 /tmp/agy/antigravity /usr/local/bin/agy \
    && rm -rf /tmp/agy /tmp/agy.tar.gz

# npm 12, pinned. The base image ships npm 10. From npm 12, a package's
# install scripts do not run unless the project lists the package in an
# "allowScripts" allowlist in package.json (built with "npm approve-scripts"),
# git and remote-URL dependencies are off, and the "min-release-age" cooldown
# in the project's .npmrc is honored. Those three closed the install-time
# path every 2026 npm supply-chain wave used. Bump the version at a two-week
# review.
RUN npm install -g npm@12.2.1

# System packages. ffmpeg is here for every project because the timelapse
# skill (installed into the container by postCreateCommand, see
# devcontainer.json) builds its video with it. Add the project's own system
# tools to the same line, one per row.
# --no-install-recommends keeps the image smaller by skipping optional
# extras; removing the apt lists afterward does the same.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    openssh-server \
    && rm -rf /var/lib/apt/lists/*

# SSH logins for the Claude desktop app and devshell. sshd never runs as a
# service and no port is opened: the Mac starts it per connection through
# `docker exec -i -u root <container> /usr/sbin/sshd -i` (the "Host *-dev"
# ProxyCommand in the Mac's ~/.ssh/config). The settings: key logins only,
# and only the normal user. The git name and signing settings from
# containerEnv already reach an SSH login through /etc/environment, which the
# container fills at start. The desktop app never forwards the SSH agent, so
# a commit there cannot be signed: SetEnv turns signing off for SSH logins
# (GIT_CONFIG_VALUE_3 is commit.gpgsign in devcontainer.json), devshell turns
# it back on because it forwards the agent, and the VS Code terminal keeps
# signing. /run/sshd is a folder sshd insists on, and ssh-keygen -A makes the
# server's own host keys, which the package does not make during an image
# build. The stack-devcontainer skill has the details.
RUN mkdir -p /run/sshd \
    && ssh-keygen -A \
    && printf '%s\n' \
    'PasswordAuthentication no' \
    'KbdInteractiveAuthentication no' \
    'PermitRootLogin no' \
    'AllowUsers node' \
    'SetEnv GIT_CONFIG_VALUE_3=false' \
    > /etc/ssh/sshd_config.d/devcontainer.conf

# Web projects only: the browser for the project's verification skill (the
# stack-verify skill explains the skill; Playwright is the library that drives
# the browser) and for the timelapse skill, which looks for it under this
# same path. Chromium is installed here, at build time, into a shared path
# every user can read, so no download happens inside a running session (the
# Bash sandbox allows only a short list of domains). Pin the same Playwright
# version in the project's package.json. --with-deps adds the system
# libraries Chromium needs. This project does not use Playwright yet, so the
# block stays off; uncomment it when it does, and bump the version at a
# two-week review.
# ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
# RUN npx --yes playwright@1.64.1 install --with-deps chromium \
#     && chmod -R a+rX /opt/playwright

# Docker creates the folders a bind mount needs as root. Claude Code must be
# able to write in ~/.claude and in ~/.claude/projects (its session files;
# the project's own transcript folder is mounted inside projects/, and a
# session started in a subfolder of the repo writes a sibling folder there),
# so both are created here, owned by the normal user, before the mounts
# land inside them.
# The global rules and app preferences arrive as the shared/ folder mount
# (see devcontainer.json). Claude Code looks for them at ~/.claude/CLAUDE.md
# and ~/.claude/settings.json, so those two are a one-line import and a
# symlink pointing into shared/.
RUN mkdir -p /home/node/.claude/projects \
    && printf '@~/.claude/shared/CLAUDE.md\n' > /home/node/.claude/CLAUDE.md \
    && ln -s shared/settings.json /home/node/.claude/settings.json \
    && chown -R node:node /home/node/.claude

# Git inside a container that the devcontainer CLI starts (the Air's dev
# script) refuses the checkout with "detected dubious ownership": Colima's
# file share shows the top folder of the checkout as root's while
# everything inside it belongs to the normal user, and git checks the top
# folder. VS Code's container on the Pro does not show this, and the
# setting is harmless there. "*" trusts every folder, which is fine inside
# a container that only ever holds this one checkout. System level, so it
# applies to whichever user runs git. Found October 12, 2026.
RUN git config --system --add safe.directory '*'

# Claude Code, installed with Anthropic's own installer as the normal user,
# so it lives in that user's home folder (~/.local/bin/claude) and can
# update itself. The Claude Code devcontainer feature, used until October
# 12, 2026, ran "npm install -g" as root, which left a package the normal
# user could not replace: every update inside a container failed with
# EACCES until the next rebuild. Installing it here also means npm 12 runs
# with no exceptions to its "install scripts off" rule. It comes last
# because ~/.claude must already exist and belong to the user. USER
# switches who runs the next lines; it goes back to root afterward so
# anything added below this block runs as before.
USER node
RUN curl -fsSL https://claude.ai/install.sh | bash
USER root
