/** Where the buttons point. The repo's own copy of this page uses GitHub's archive so it never expires. */
export interface Download {
  label: string;
  note: string;
  url: string;
}

const REPO = "https://github.com/MrRealORG/danger-animation";

const pages: Download[] = [
  { label: "DOWNLOAD", note: "ZIP from GitHub", url: `${REPO}/archive/refs/heads/main.zip` },
  { label: "SOURCE", note: "github.com", url: REPO },
];

export const downloads = pages;
