import mongoose, { Schema, Document, Model } from 'mongoose';

export interface IFileHistory extends Document {
  userId: string;
  fileName: string;
  fileType: string;
  content: string;
  toolType: string;
  createdAt: Date;
  updatedAt: Date;
}

const FileHistorySchema = new Schema<IFileHistory>(
  {
    userId: { type: String, required: true, index: true },
    fileName: { type: String, required: true },
    fileType: { type: String, default: 'text' },
    content: { type: String, required: true },
    toolType: { type: String, default: 'paraphrase' },
  },
  { timestamps: true }
);

FileHistorySchema.index({ userId: 1, createdAt: -1 });

export const FileHistory: Model<IFileHistory> =
  mongoose.models.FileHistory ||
  mongoose.model<IFileHistory>('FileHistory', FileHistorySchema);
