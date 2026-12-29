import * as React from "react";
import { createRoot, type Root } from "react-dom/client";
import PhotoCardGlobe from "@/components/originkit/ui/photo-card-globe";

const MOUNT_ID = "originkit-photo-card-globe-root";
let activeRoot: Root | null = null;

function supportsWebGL2(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2"));
  } catch {
    return false;
  }
}

function GlobeFallback({ message }: { message: string }) {
  return (
    <div
      role="status"
      data-testid="atlas-globe-fallback"
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "12px",
        padding: "24px",
        textAlign: "center",
        color: "rgba(255,255,255,0.72)",
        background:
          "radial-gradient(circle at 50% 50%, rgba(16,185,129,0.12), rgba(6,6,10,0.98) 65%)",
      }}
    >
      <div
        style={{
          fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
          fontSize: "11px",
          letterSpacing: "0.28em",
          color: "rgba(110,231,183,0.9)",
          textTransform: "uppercase",
        }}
      >
        ATLAS · 3D VIEW UNAVAILABLE
      </div>
      <div style={{ fontSize: "14px", maxWidth: "420px", lineHeight: 1.5 }}>{message}</div>
    </div>
  );
}

class GlobeErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): { hasError: boolean } {
    return { hasError: true };
  }

  componentDidCatch(error: Error): void {
    console.warn("[SonicDNA Atlas] PhotoCardGlobe failed to initialize:", error.message);
  }

  render() {
    if (this.state.hasError) {
      return (
        <GlobeFallback message="Interactive WebGL globe could not initialize in this browser. Refresh or try a WebGL2-enabled browser." />
      );
    }
    return this.props.children;
  }
}

function AtlasGlobeShell() {
  const [webglReady, setWebglReady] = React.useState<boolean | null>(null);

  React.useEffect(() => {
    setWebglReady(supportsWebGL2());
  }, []);

  if (webglReady === null) {
    return (
      <div
        role="status"
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
          fontSize: "11px",
          letterSpacing: "0.28em",
          color: "rgba(255,255,255,0.45)",
        }}
      >
        INITIALIZING ATLAS…
      </div>
    );
  }

  if (!webglReady) {
    return (
      <GlobeFallback message="WebGL2 is unavailable in this browser or device, so the interactive 3D Atlas globe cannot render here." />
    );
  }

  return (
    <GlobeErrorBoundary>
      <PhotoCardGlobe
        count={152}
        scale={103}
        text="ATLAS"
        background="#00000000"
        style={{
          width: "100%",
          height: "100%",
          minWidth: 0,
          minHeight: 0,
        }}
      />
    </GlobeErrorBoundary>
  );
}

function mountPhotoCardGlobe() {
  const container = document.getElementById(MOUNT_ID);
  if (!container) return;
  if (activeRoot) {
    activeRoot.unmount();
    activeRoot = null;
  }
  activeRoot = createRoot(container);
  activeRoot.render(
    <React.StrictMode>
      <AtlasGlobeShell />
    </React.StrictMode>
  );
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", mountPhotoCardGlobe, { once: true });
} else {
  mountPhotoCardGlobe();
}

window.addEventListener("beforeunload", () => {
  if (activeRoot) {
    activeRoot.unmount();
    activeRoot = null;
  }
});
