const MAX_SIDE = 1600;

/** Re-saves a picture as a smaller JPEG. This also drops hidden details such as where it was taken. */
export const shrinkPicture = async (file) => {
    const url = URL.createObjectURL(file);
    try {
        const img = new Image();
        img.src = url;
        await img.decode();
        const scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
        const canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(img.naturalWidth * scale));
        canvas.height = Math.max(1, Math.round(img.naturalHeight * scale));
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = 'white';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.85));
        if (!blob) throw new Error('empty picture');
        return blob;
    } catch (err) {
        err.pictureMessage = "We couldn't read that picture. Please try a PNG or JPEG.";
        throw err;
    } finally {
        URL.revokeObjectURL(url);
    }
};
