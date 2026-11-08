import { redirect } from "next/navigation";

// Reserve this route until student profiles are available.
export default function Profile() {
  redirect("/topics");
}
