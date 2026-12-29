import * as React from "react";
import { createRoot, type Root } from "react-dom/client";
import PhotoCardGlobe from "@/components/originkit/ui/photo-card-globe";

const MOUNT_ID = "originkit-photo-card-globe-root";
let activeRoot: Root | null = null;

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
