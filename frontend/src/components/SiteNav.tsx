import Link from "next/link";
import styles from "@/styles/siteNav.module.css";

const LINKS = [
  { href: "/", id: "players", label: "Players" },
  { href: "/redraft-projections/board", id: "redraft", label: "Redraft projections" },
  { href: "/ratings", id: "ratings", label: "Team Elo" },
] as const;

type PageId = (typeof LINKS)[number]["id"];

export default function SiteNav({ current }: { current: PageId }) {
  return (
    <nav className={styles.routes} aria-label="CAMTHOMAS pages">
      {LINKS.map(item =>
        item.id === current ? (
          <span key={item.id} className={styles.routeOn}>
            {item.label}
          </span>
        ) : (
          <Link key={item.id} href={item.href} className={styles.route}>
            {item.label}
          </Link>
        ),
      )}
    </nav>
  );
}
