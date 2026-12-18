import { createFileRoute, redirect } from "@tanstack/react-router";

// RAHYX-6G opens on the wireless PHY dashboard.
export const Route = createFileRoute("/")({
  beforeLoad: () => {
    throw redirect({ to: "/wireless" });
  },
});
