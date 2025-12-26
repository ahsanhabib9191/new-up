import mongoose, { Schema, Document, Model } from 'mongoose';

export interface IParaphraseHistory extends Document {
  userId: string;
  originalText: string;
  paraphrasedText: string;
  mode: string;
  createdAt: Date;
  updatedAt: Date;
}

const ParaphraseHistorySchema = new Schema<IParaphraseHistory>(
  {
    userId: { type: String, required: true, index: true },
    originalText: { type: String, required: true },
    paraphrasedText: { type: String, required: true },
    mode: { type: String, required: true },
  },
  { timestamps: true }
);

ParaphraseHistorySchema.index({ userId: 1, createdAt: -1 });

export const ParaphraseHistory: Model<IParaphraseHistory> =
  mongoose.models.ParaphraseHistory ||
  mongoose.model<IParaphraseHistory>('ParaphraseHistory', ParaphraseHistorySchema);
