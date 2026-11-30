const sourceUrl =
  import.meta.env.VITE_SOURCE_URL?.trim() || "https://github.com/giraygi/causalomics";

export default function SourceLink() {
  return (
    <a className="source-link" href={sourceUrl} target="_blank" rel="noopener noreferrer">
      Source code (AGPL-3.0-only)
    </a>
  );
}
