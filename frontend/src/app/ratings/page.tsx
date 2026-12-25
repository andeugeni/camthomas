import type { Metadata } from "next";
import TeamElo from "@/components/ratings/TeamElo";

export const metadata: Metadata = {
  title: "CAMTHOMAS · Team Elo",
  description: "NBA teams ranked with chess-style Elo from opening night, scored every Saturday",
};

export default function RatingsPage() {
  return <TeamElo />;
}
