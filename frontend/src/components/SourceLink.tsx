const sourceVersion = __APP_VERSION__;
const defaultSourceUrl =
  `https://github.com/giraygi/expressionlens/tree/v${sourceVersion}`;

function getSourceUrl(value: string | undefined) {
  const candidate = value?.trim();
  if (!candidate) return defaultSourceUrl;

  let url: URL;
  try {
    url = new URL(candidate);
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    console.warn("Ignoring invalid VITE_SOURCE_URL; using the default source URL.");
    return defaultSourceUrl;
  }

  if (url.protocol !== "http:" && url.protocol !== "https:") {
    console.warn("Ignoring non-HTTP VITE_SOURCE_URL; using the default source URL.");
    return defaultSourceUrl;
  }
  return url.href;
}

const sourceUrl = getSourceUrl(import.meta.env.VITE_SOURCE_URL);

export default function SourceLink() {
  return (
    <a
      className="source-link"
      href={sourceUrl}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Source code for version ${sourceVersion}, licensed under AGPL-3.0-only`}
    >
      Source (v{sourceVersion})
    </a>
  );
}
