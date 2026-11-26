import { useState } from "react";
import toast from "react-hot-toast";

import { useUploadReceipt } from "../../hooks/useReceiptMutations";
import { getApiErrorMessage } from "../../utils/apiError";

function ReceiptUploader() {
  const [file, setFile] = useState<File | null>(
    null,
  );

  const uploadMutation =
    useUploadReceipt();

  async function handleUpload() {
    if (!file) {
      toast.error(
        "Please select a receipt."
      );
      return;
    }

    try {
      await uploadMutation.mutateAsync(
        file,
      );

      toast.success("Receipt saved. OCR will run in the background.");

      setFile(null);
    } catch (error) {
      toast.error(getApiErrorMessage(error, "Upload failed. Check your connection and try again."));
    }
  }

  return (
    <div className="rounded-xl border bg-white p-6 shadow">
      <h2 className="mb-4 text-xl font-semibold">Upload Receipt</h2>
      <p className="mb-4 text-sm text-slate-600">PNG images up to 10 MB are currently supported. OCR processing runs in the background.</p>

      <input
        type="file"
        accept="image/png,.png"
        aria-label="Choose a PNG receipt image"
        onChange={(e) =>
          setFile(
            e.target.files?.[0] ?? null
          )
        }
      />

      {file && (
        <p className="mt-3 text-sm text-gray-500">
          {file.name}
        </p>
      )}

      <button
        type="button"
        onClick={handleUpload}
        disabled={uploadMutation.isPending}
        className="mt-5 rounded-lg bg-blue-600 px-5 py-2 text-white hover:bg-blue-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50"
      >
        {uploadMutation.isPending
          ? "Uploading..."
          : "Upload Receipt"}
      </button>
    </div>
  );
}

export default ReceiptUploader;
