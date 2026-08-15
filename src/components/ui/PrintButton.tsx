"use client";

import { Button } from "./Button";
import { Printer } from "lucide-react";

export function PrintButton() {
  return (
    <Button variant="secondary" size="sm" onClick={() => window.print()}>
      <Printer className="h-4 w-4" /> Print / Save as PDF
    </Button>
  );
}
