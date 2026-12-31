const LONGEST_SIDE = 2000; // enough to read handwriting on a whole page

/** Phone photos are much larger than needed. A smaller copy is sent instead, which also leaves
 * out where the photo was taken. Returns null if the browser cannot read the picture. */
export async function smaller(file: File): Promise<File | null> {
  try {
    const photo = await createImageBitmap(file);
    const scale = Math.min(1, LONGEST_SIDE / Math.max(photo.width, photo.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(photo.width * scale);
    canvas.height = Math.round(photo.height * scale);
    const pen = canvas.getContext("2d")!;
    pen.fillStyle = "white"; // behind transparent parts
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.drawImage(photo, 0, 0, canvas.width, canvas.height);
    photo.close();
    const data = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
    return data && new File([data], file.name.replace(/\.[^.]*$/, "") + ".jpg", { type: "image/jpeg" });
  } catch {
    return null;
  }
}
