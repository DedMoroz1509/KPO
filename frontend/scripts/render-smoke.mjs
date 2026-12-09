import React from "react";
import { renderToString } from "react-dom/server";
import { createServer } from "vite";

const vite = await createServer({
  server: { middlewareMode: true },
  appType: "custom",
  optimizeDeps: { noDiscovery: true },
});
try {
  const { default: AuthPage } = await vite.ssrLoadModule("/src/AuthPage.jsx");
  const { default: App } = await vite.ssrLoadModule("/src/App.jsx");
  const auth = renderToString(
    React.createElement(AuthPage, { onAuthenticate: async () => {} }),
  );
  const root = renderToString(React.createElement(App));
  if (
    !auth.includes('type="email"') ||
    !auth.includes('type="password"') ||
    !root.includes("app-loading")
  ) {
    throw new Error("React rendered incomplete HTML");
  }
  console.log("React render passed: authentication form and app root");
} finally {
  await vite.close();
}
