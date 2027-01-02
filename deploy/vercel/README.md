# The online copy

These files are all that Vercel is sent. It needs no key, no database and no paid plan.

1. Push the commit you want online, and wait for its checks to pass.
2. In a copy of this folder, put that commit's full id in `vercel.json`, in place of `main`.
3. Run `npx vercel deploy --prod` there.

`build.sh` downloads that commit from GitHub, builds the page and leaves out everything that needs a model, MySQL or a password. The main address is public as soon as a deployment finishes.
