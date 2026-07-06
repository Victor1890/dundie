import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/modules/ui/components/dialog";
import { Input } from "@/modules/ui/components/input";
import { Label } from "@/modules/ui/components/label";
import { Button } from "@/modules/ui/components/button";
import { LoaderCircle, Phone, Sparkles } from "lucide-react";
import type { IUser } from "@/modules/voice-avatar/store";
import { useState } from "react";

interface PreCallModalProps {
  open: boolean;
  callerName: string;
  onStart: (info: IUser) => Promise<void>;
}

export function PreCallModal({ open, callerName, onStart }: PreCallModalProps) {
  const [user, setUser] = useState<IUser>({} as IUser);
  const [isLoading, setIsLoading] = useState(false);

  const canStart = user?.name?.trim()?.length > 0;

  const handleSubmit = async (e: React.SubmitEvent) => {
    setIsLoading(true);
    e.preventDefault();
    if (!canStart) return;
    await onStart(user);
    setIsLoading(false);
  };

  return (
    <Dialog open={open}>
      <DialogContent
        className="sm:max-w-md border-border bg-card"
        showCloseButton={false}
        onInteractOutside={(e) => e.preventDefault()}
        onEscapeKeyDown={(e) => e.preventDefault()}
      >
        <DialogHeader>
          <div className="mx-auto mb-2 flex h-12 w-12 items-center justify-center rounded-full bg-primary/15 text-primary">
            <Sparkles className="h-6 w-6" />
          </div>
          <DialogTitle className="text-center text-xl">
            Before you call {callerName}
          </DialogTitle>
          <DialogDescription className="text-center text-pretty">
            Share a few details so {callerName} can make the conversation feel
            personal.
          </DialogDescription>
        </DialogHeader>

        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-4 py-2 text-muted-foreground"
        >
          <div className="flex flex-col gap-2">
            <Label htmlFor="name">
              Your name <span className="text-destructive">*</span>
            </Label>
            <Input
              id="name"
              className="border-border"
              value={user.name}
              onChange={(e) =>
                setUser((prev) => ({ ...prev, name: e.target.value }))
              }
              placeholder="e.g. Alex Johnson"
              autoFocus
              required
            />
          </div>

          <div className="flex flex-col gap-2">
            <Label htmlFor="nickname">What should we call you?</Label>
            <Input
              id="nickname"
              className="border-border"
              value={user.nickname}
              onChange={(e) =>
                setUser((prev) => ({ ...prev, nickname: e.target.value }))
              }
              placeholder="e.g. Al"
            />
          </div>

          <DialogFooter className="mt-2">
            <Button
              type="submit"
              disabled={!canStart || isLoading}
              className="w-full gap-2 rounded-full font-semibold text-primary-foreground"
              size="lg"
            >
              {!isLoading && (
                <Phone className="h-4 w-4" />
              )}
              Start call
              {isLoading && <LoaderCircle className="h-4 w-4 animate-spin" />}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
