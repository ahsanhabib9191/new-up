import mongoose, { Schema, Document, Model } from 'mongoose';

export interface IAutoFreezeTerm extends Document {
  userId: string;
  term: string;
  isDisabled: boolean;
  createdAt: Date;
  updatedAt: Date;
}

const AutoFreezeTermSchema = new Schema<IAutoFreezeTerm>(
  {
    userId: { type: String, required: true, index: true },
    term: { type: String, required: true },
    isDisabled: { type: Boolean, default: true },
  },
  { timestamps: true }
);

AutoFreezeTermSchema.index({ userId: 1, term: 1 }, { unique: true });

export const AutoFreezeTerm: Model<IAutoFreezeTerm> =
  mongoose.models.AutoFreezeTerm ||
  mongoose.model<IAutoFreezeTerm>('AutoFreezeTerm', AutoFreezeTermSchema);
