import mongoose, { Schema, Document, Model } from 'mongoose';

export interface ICustomMode extends Document {
  userId: string;
  name: string;
  description: string;
  prompt: string;
  isActive: boolean;
  createdAt: Date;
  updatedAt: Date;
}

const CustomModeSchema = new Schema<ICustomMode>(
  {
    userId: { type: String, required: true, index: true },
    name: { type: String, required: true },
    description: { type: String, default: '' },
    prompt: { type: String, required: true },
    isActive: { type: Boolean, default: true },
  },
  { timestamps: true }
);

CustomModeSchema.index({ userId: 1, name: 1 }, { unique: true });

export const CustomMode: Model<ICustomMode> =
  mongoose.models.CustomMode ||
  mongoose.model<ICustomMode>('CustomMode', CustomModeSchema);
