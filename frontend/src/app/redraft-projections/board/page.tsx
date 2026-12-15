import type { Metadata } from "next";
import RedraftBoard from "@/components/redraft/RedraftBoard";

export const metadata: Metadata = {
  title: "CAMTHOMAS · Redraft board",
  description: "Market rankings vs CAMTHOMAS redraft projections",
};

export default function RedraftBoardPage() {
  return <RedraftBoard />;
}