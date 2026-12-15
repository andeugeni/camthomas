"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import siteBtn from "@/styles/siteButton.module.css";
import styles from "@/styles/AboutButton.module.css";

const AboutModal = dynamic(() => import("./AboutModal"), { ssr: false });

export default function AboutButton() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        type="button"
        className={`${siteBtn.btn} ${styles.floating}`}
        onClick={() => setOpen(true)}
      >
        About CAMTHOMAS
      </button>
      {open && <AboutModal onClose={() => setOpen(false)} />}
    </>
  );
}