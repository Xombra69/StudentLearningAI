"use client";

import { useEffect, useState } from "react";
import { AVATARS } from "@/lib/avatars";
import { useSession } from "@/lib/session";
import styles from "./picture.module.css";

const PHOTOS_KEPT = 100;
const photos = new Map<string, Promise<string>>();

/** Shows the student's own photo, or the small picture they chose. It fills the circle around it. */
export default function Picture({ avatar, photo }: { avatar: string; photo?: string | null }) {
  const { request } = useSession();
  const [shown, setShown] = useState<{ id: string; url: string } | null>(null);

  useEffect(() => {
    if (!photo) return;
    let here = true;
    let url = photos.get(photo);
    if (!url) {
      // A photo never changes, so it is asked for once. A data URL needs no cleaning up
      url = request<Blob>(`/photos/${photo}`).then(
        (data) =>
          new Promise<string>((done, failed) => {
            const reader = new FileReader();
            reader.onload = () => done(String(reader.result));
            reader.onerror = failed;
            reader.readAsDataURL(data);
          }),
      );
      if (photos.size >= PHOTOS_KEPT) photos.clear();
      photos.set(photo, url);
    }
    url.then(
      (found) => here && setShown({ id: photo, url: found }),
      () => photos.delete(photo), // tried again the next time
    );
    return () => {
      here = false;
    };
  }, [photo, request]);

  // eslint-disable-next-line @next/next/no-img-element -- a private photo, already small
  if (photo && shown?.id === photo) return <img src={shown.url} alt="" className={styles.photo} />;
  return AVATARS[avatar]?.picture;
}
