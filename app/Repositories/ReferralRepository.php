<?php

namespace App\Repositories;

use App\Models\Master;
use App\Models\Referral;
use App\Models\ReferralEarning;
use Illuminate\Support\Collection;

class ReferralRepository
{
    public function findReferrerByCode(string $code): ?Master
    {
        return Master::query()->where('referral_code', $code)->first();
    }

    public function firstOrCreateForReferred(Master $referred, Master $referrer): Referral
    {
        return Referral::query()->firstOrCreate(
            [
                'referred_master_id' => $referred->id,
            ],
            [
                'referrer_master_id' => $referrer->id,
                'program' => Referral::PROGRAM_MASTER_INVITE,
                'status' => Referral::STATUS_PENDING,
            ]
        );
    }

    /**
     * @return Collection<int, Referral>
     */
    public function referredMasters(int $referrerId): Collection
    {
        return Referral::query()
            ->where('referrer_master_id', $referrerId)
            ->with('referredMaster')
            ->orderBy('id')
            ->get();
    }

    /**
     * @return array<int, int> referral_id => accrued amount
     */
    public function accruedAmountsByReferral(int $referrerId): array
    {
        return ReferralEarning::query()
            ->where('referrer_master_id', $referrerId)
            ->selectRaw('referral_id, SUM(amount) as total')
            ->groupBy('referral_id')
            ->pluck('total', 'referral_id')
            ->map(fn ($amount) => (int) $amount)
            ->all();
    }

    /**
     * @return array{accruedTotal: int, pendingTotal: int, paidTotal: int}
     */
    public function earningsTotals(int $referrerId): array
    {
        $row = ReferralEarning::query()
            ->where('referrer_master_id', $referrerId)
            ->selectRaw('COALESCE(SUM(amount), 0) as accrued_total')
            ->selectRaw(
                'COALESCE(SUM(CASE WHEN status = ? THEN amount ELSE 0 END), 0) as pending_total',
                [ReferralEarning::STATUS_PENDING]
            )
            ->selectRaw(
                'COALESCE(SUM(CASE WHEN status = ? THEN amount ELSE 0 END), 0) as paid_total',
                [ReferralEarning::STATUS_PAID]
            )
            ->first();

        return [
            'accruedTotal' => (int) ($row->accrued_total ?? 0),
            'pendingTotal' => (int) ($row->pending_total ?? 0),
            'paidTotal' => (int) ($row->paid_total ?? 0),
        ];
    }

    public function countRewardedReferrals(int $referrerId): int
    {
        return Referral::query()
            ->where('referrer_master_id', $referrerId)
            ->where('status', Referral::STATUS_REWARDED)
            ->count();
    }
}
