// Index for `/reports` — there is no list view here (dashboard owns that).
// Redirect keeps the segment registered for `/reports/[id]` and gives a
// sensible landing if someone hits `/reports` directly.
import { redirect } from "next/navigation";

export default function ReportsIndexPage() {
  redirect("/dashboard");
}
